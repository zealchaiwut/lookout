# S4 Diagrams and Map

- Date: 2026-12-07
- Sprint label: sprint-29
- Default labels: lookout, ui-v2, diagrams (plus `backlog`; the `uat` tag is omitted because it collides with the `UAT` state label)
- Sprint goal: Diagrams always has an index and never 404s; Map shows one feature at a time in runtime columns.
- Depends on: S1.
- Status: queued (created; dispatch after dependencies merge)

## Context

The Diagrams nav link points to diagrams/index.html, which is never built, so it shows not found. screen_diagrams.py and diagram_render.py already draw screen and feature diagrams; map_view.py draws the Map page. Boards: Diagrams.dc.html and Map.dc.html.

Design source: docs/design/ui-v2/ (SPEC.md plus one .dc.html mockup per page, exported from the Lookout UI review v2 canvas). Read SPEC.md and the boards named in each ticket before coding; match layout, copy, tokens and behaviour. The boards are mockups, not code to ship: rebuild each page in the site generator (render_site.py and the page modules) and assets/lookout.css and assets/lookout.js.

Invariants: one script (assets/lookout.js, defer); JavaScript may drive interaction but every page shows its content with JavaScript off; POST endpoints stay localhost only with the origin check from #150; human-owned files (features.yaml, decisions.md, the findings review file) change only through explicit user actions; standard library only, except the optional capture extra introduced in S7; placeholders in the boards ([N], [value], [UAT url]) are never shipped as copy.

## Prompts

```
Build site/<project>/diagrams/index.html to Diagrams.dc.html: title and explanation, filter chips All, System, Screens, Features with counts, a section per screen with one card per sub-view (thumbnail rendered as a small static SVG preview of the diagram, title, one-line summary such as scripts → APIs → tables counts), and a System and features grid. Cards link to the full diagram pages. Filters work in lookout.js and all sections are visible with JavaScript off. AC: perf-coach shows the Training Log, Plan and Performance cards and one card per confirmed feature; every card link resolves; the nav Diagrams link opens this page for every project.
---
When a diagram cannot be built, keep its card with an accent dashed border, the reason in plain words (for example the script calls an API the code index could not resolve, with the unresolved call) and a Build diagram button. The button posts to a new localhost-only POST /build/diagram/<project>/<kind>/<id> on serve_site that runs only that diagram stage and rebuilds the index. Any link to a diagram that does not exist redirects to the index with that card highlighted via a fragment. AC: requesting a missing diagram URL never returns 404; the Performance sub-view on perf-coach shows its reason if it cannot be built; the build endpoint rejects non-localhost and cross-origin requests and rebuilds only the requested diagram.
---
Generate a System diagram per project from targets.yaml runtimes and the code index: one zone per runtime, boxes for the main parts (screens group, API service, worker jobs, database tables, external services) and arrows for calls, using diagram_render.py with the existing geometry lint and the overview plus detail split above 9 boxes. Link it from the project home How it runs strip and the Diagrams index. AC: perf-coach system diagram shows browser, Render, Neon and Mac mini zones with the job_queue link between Render and the worker; lint passes; a project without runtimes gets a single-zone diagram.
---
Rebuild the Map page to Map.dc.html. Left: feature picker with a filter field, grouped by area. Main: title, view switch Whole feature or Focus on selected, the feature diagram drawn in runtime columns (bands from targets.yaml runtimes, one accent focal node, every box a link), then a selected box panel (kind, name, one-line description, Open code, Wiki, Trace from here) and Also part of chips naming boxes shared with other features. Clicking a box selects it in lookout.js; Focus dims everything not connected to the selection. Without JavaScript the panel shows the feature entry point. AC: perf-coach Race finish estimate shows Performance, the API, estimate_race_finish and its three modules and the workouts table in their columns; Also part of lists the features that share workouts; at most two accent elements on screen.
```

## Posted issues

| # | Title | Issue |
|---|---|---|
| 1 | Diagrams index page | #173 |
| 2 | Missing diagram state and build one stage | #174 |
| 3 | System diagram | #175 |
| 4 | Map page: feature picker, runtime columns and selection panel | #176 |
