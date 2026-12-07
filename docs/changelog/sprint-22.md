# sprint-22 changelog

- #131: `diagram_render.py` — inline-SVG renderer for feature graphs in the diagram-design grammar (runtime-zone columns, orthogonal rounded connectors, max 2 accent nodes, overview + detail split above 9 nodes) plus `lint_svg` geometry lint
- #132: `screen_diagrams.py` — screen diagrams from the code-index `screens` map (page -> scripts -> API routes -> handlers -> tables), one diagram per sub-view (`screen_views` in `targets.yaml`); complete with JS off
- #133: `map_view.py` — Map page (`site/map/index.html`), one feature at a time with focus mode and "Also part of"; static SVG plus node list, `lookout.js` only adds tabs/focus
- #134: `trace_view.py` — Trace page (symptom search, backward walk from UI nodes with runtime badges) and Findings page (stale-doc, hypothesis, confirmed findings from wiki Debug sections and `drift.md`, with stable ids and verify snippets)

`render_site.py` builds the Map, Trace and Findings pages per project; a broken graph skips the page rather than failing the site.
- #155: Trace index/table anchors are now slugged (`table-<slug>`, collision-safe) so unusual table names give valid fragments; drift-derived findings linking to the `drift` page is confirmed intended (pinned by test); `FrontendAdapter._resolve` suffix/`/`-boundary matching now has a direct unit test.
