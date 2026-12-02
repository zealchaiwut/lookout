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

  // Highlight: mark the element targeted by the URL hash.
  function highlight() {
    doc.querySelectorAll(".hl").forEach(function (e) { e.classList.remove("hl"); });
    if (location.hash.length > 1) {
      var el = doc.getElementById(decodeURIComponent(location.hash.slice(1)));
      if (el) el.classList.add("hl");
    }
  }
  window.addEventListener("hashchange", highlight);
  highlight();
})();
