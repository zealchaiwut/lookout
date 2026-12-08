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
})();
