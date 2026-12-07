# S1 Shell and look

- Date: 2026-12-07
- Sprint label: sprint-26
- Default labels: lookout, ui-v2, shell (plus `backlog`; the `uat` tag is omitted because it collides with the `UAT` state label)
- Sprint goal: Every page sits on the new shell: tokens, top bar, footer stamp, feature sidebar and search.
- Depends on: none.
- Status: ready (created, not yet dispatched)

## Context

The 7 Dec build works but reads as a raw dump: the project link is a tiny arrow, the version stamp sits where search should be, Resync is a separate bar, the sidebar lists /api routes, and the Diagrams link points at diagrams/index.html which nothing builds. This sprint replaces the shared shell; later sprints rebuild each page on it.

Design source: docs/design/ui-v2/ (SPEC.md plus one .dc.html mockup per page, exported from the Lookout UI review v2 canvas). Read SPEC.md and the boards named in each ticket before coding; match layout, copy, tokens and behaviour. The boards are mockups, not code to ship: rebuild each page in the site generator (render_site.py and the page modules) and assets/lookout.css and assets/lookout.js.

Invariants: one script (assets/lookout.js, defer); JavaScript may drive interaction but every page shows its content with JavaScript off; POST endpoints stay localhost only with the origin check from #150; human-owned files (features.yaml, decisions.md, the findings review file) change only through explicit user actions; standard library only, except the optional capture extra introduced in S7; placeholders in the boards ([N], [value], [UAT url]) are never shipped as copy.

## Prompts

```
Rebuild the site styles from docs/design/ui-v2/SPEC.md (Tokens) and the boards. Replace the colour and type tokens in the tokens source behind assets/lookout.css with the v2 values and load Instrument Serif, Geist and Geist Mono. Add shared classes used by every page builder: page title, card, panel, chip and filter chip (default, active, warning), button (primary, secondary), status badge (to review, confirmed, dismissed, verified, docs disagree), kind badge (doc, bug, contradiction), empty state, missing-source line, mono label, and footer stamp. Update the render_site.py header comment: one script is still allowed and it may now drive interaction, provided content renders with JavaScript off. AC: one stylesheet holds every token and component class and no page builder emits inline colours; the existing contrast lint passes at 4.5:1; a style guide page at site/_styleguide.html renders every component; existing pages still render.
---
Rework render_shell_header to match TopBar.dc.html. Left: wordmark, then the project switcher pill (accent border and tint, dot, project name, caret) that opens a menu of all targets and keeps the current page type when switching. Nav in this order: Overview, Features, Screens, Wiki, Diagrams, Map, Trace, Findings, active item in ink. Right: the search field, then a Resync button that opens the Resync panel (the panel itself is S8; until then it opens a simple panel with the two existing resync actions). Remove the separate resync bar. Move the version stamp (branch · short sha · built date time) to a footer at the bottom right of every page. Without JavaScript the switcher is a details/summary menu and Resync is a link to a resync page. AC: every page has the new header and footer; the switcher lists all targets from targets.yaml and lands on the same page type; nav links resolve for every project (no 404, missing pages land on their index with an explanation); header wraps cleanly at 390 px wide; works with JavaScript off.
---
Replace the sidebar tree on project pages with the feature sidebar from Main.dc.html. By area: confirmed features from features.yaml grouped by area, current page highlighted. By screen: screens from the code index screens map, each listing the features that touch it. By code: the existing vault and route tree, unchanged. Remember the chosen tab in localStorage. When suggestions are pending, show the dashed box with the count and a link to the review page. If a project has no features.yaml, By area shows an empty state that explains how features get suggested and links to Resync. AC: perf-coach shows its confirmed features by area and 151 pending; a project with no catalog shows the empty state; By code matches today; the sidebar renders with JavaScript off (all three lists present, two collapsed).
---
Build a search index per project at render time (site/<project>/search-index.json): confirmed and suggested features (label, area, entry points), API routes, source files from the code index, wiki headings, and findings. The header search field queries it in lookout.js with results grouped by kind (Features, APIs, Files, Wiki, Findings), arrow keys and Enter, and Cmd+K or / to focus. Without JavaScript the form submits to search.html, which lists all entries of the index grouped by kind with an in-page anchor filter. AC: typing reconcile on perf-coach shows the sync feature, the reconcile routes and services files; Cmd+K focuses search on every page; the index for perf-coach is under 1 MB; search.html works with JavaScript off.
```

## Posted issues

| # | Title | Issue |
|---|---|---|
| 1 | Design tokens and shared components | #162 |
| 2 | Top bar, project switcher and footer stamp | #163 |
| 3 | Feature sidebar: by area, by screen, by code | #164 |
| 4 | Search across features, APIs, files and findings | #165 |
