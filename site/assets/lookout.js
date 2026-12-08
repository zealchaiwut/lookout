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

  // Resync: the top-bar link opens the panel in place; without JS it is a plain link to resync.html.
  doc.querySelectorAll("[data-resync-toggle]").forEach(function (a) {
    var panel = doc.getElementById("resync-panel");
    if (!panel) return;
    a.addEventListener("click", function (e) {
      e.preventDefault();
      panel.classList.toggle("open");
    });
  });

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

  // Trace view: filter the index as you type. Without JS the full list shows.
  doc.querySelectorAll("input[data-trace-search]").forEach(function (box) {
    var items = doc.querySelectorAll(".trace-index li");
    box.addEventListener("input", function () {
      var qs = box.value.toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);
      items.forEach(function (li) {
        var t = li.getAttribute("data-index") || "";
        li.hidden = qs.length > 0 && !qs.some(function (q) { return t.indexOf(q) >= 0; });
      });
    });
  });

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

  // Search: header field queries <project>/search-index.json, grouped by kind. Without JS the
  // form submits to search.html. Cmd/Ctrl+K or "/" focuses the field on every page.
  (function () {
    var form = doc.querySelector("form.shell-search");
    if (!form) return;
    var input = form.querySelector("input[name=q]");
    var url = form.getAttribute("data-search-index"), prefix = form.getAttribute("data-prefix") || "";
    var KINDS = [["features", "Features"], ["apis", "APIs"], ["files", "Files"], ["wiki", "Wiki"], ["findings", "Findings"]];
    var data = null, loading = false, box = doc.createElement("div"), active = -1, links = [];
    box.className = "search-results"; box.hidden = true; box.setAttribute("role", "listbox");
    form.appendChild(box);
    function load(cb) {
      if (data) return cb();
      if (loading || !url) return;
      loading = true;
      fetch(url).then(function (r) { return r.json(); })
        .then(function (d) { data = d; cb(); }).catch(function () { loading = false; });
    }
    function setActive(i) {
      if (!links.length) return;
      active = (i + links.length) % links.length;
      links.forEach(function (a, n) { a.classList.toggle("active", n === active); });
    }
    function render() {
      var q = input.value.trim().toLowerCase();
      box.textContent = ""; links = []; active = -1;
      if (!q || !data) { box.hidden = true; return; }
      KINDS.forEach(function (k) {
        var hits = data.filter(function (e) {
          return e.k === k[0] && (e.t + " " + e.s).toLowerCase().indexOf(q) !== -1;
        }).slice(0, 8);
        if (!hits.length) return;
        var h = doc.createElement("div"); h.className = "search-kind"; h.textContent = k[1]; box.appendChild(h);
        hits.forEach(function (e) {
          var a = doc.createElement(e.h ? "a" : "span");
          a.className = "search-hit"; a.setAttribute("role", "option");
          if (e.h) a.href = prefix + e.h;
          a.textContent = e.t;
          if (e.s) { var s = doc.createElement("small"); s.textContent = " " + e.s; a.appendChild(s); }
          box.appendChild(a); links.push(a);
        });
      });
      if (!links.length) { var n = doc.createElement("div"); n.className = "search-kind"; n.textContent = "No matches"; box.appendChild(n); }
      box.hidden = false;
    }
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

/* Features review page (#170): filters and in-page selection; without JS rows are anchor links. */
(function(){document.documentElement.classList.add('js');
document.querySelectorAll('section.fp').forEach(function(sec){
 var filt='candidate';
 function apply(){var cur=sec.querySelector('.fp-area.cur');
  sec.querySelectorAll('.fp-row').forEach(function(r){var s=r.dataset.status,ok=true;
   if(filt==='candidate'||filt==='confirmed'||filt==='dismissed')ok=s===filt;
   else if(filt==='screen')ok=r.classList.contains('has-screen');
   else if(filt==='dup')ok=r.classList.contains('dup');
   r.hidden=!ok;});}
 function show(id){sec.querySelectorAll('.detail').forEach(function(d){d.classList.toggle('sel',d.dataset.id===id)});
  sec.querySelectorAll('.fp-row').forEach(function(r){r.classList.toggle('sel',r.dataset.id===id)});}
 function area(a){sec.querySelectorAll('.fp-area').forEach(function(x){x.classList.toggle('cur',x.dataset.area===a)});
  var f=sec.querySelector('.fp-area.cur .fp-row:not([hidden])');if(f)show(f.dataset.id);}
 sec.querySelectorAll('.chip').forEach(function(c){c.addEventListener('click',function(e){e.preventDefault();
  filt=c.dataset.filter;sec.querySelectorAll('.chip').forEach(function(x){x.classList.toggle('on',x===c)});apply();});});
 sec.querySelectorAll('.fp-row a').forEach(function(a){a.addEventListener('click',function(e){e.preventDefault();
  show(a.parentNode.dataset.id);});});
 sec.querySelectorAll('.next-area').forEach(function(a){a.addEventListener('click',function(e){e.preventDefault();
  area(a.dataset.next);});});
 apply();var f=sec.querySelector('.fp-area.cur .fp-row:not([hidden])');if(f)show(f.dataset.id);
});})();
