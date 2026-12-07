# S5 Trace and Findings

- Date: 2026-12-07
- Sprint label: sprint-30
- Default labels: lookout, ui-v2, trace, findings (plus `backlog`; the `uat` tag is omitted because it collides with the `UAT` state label)
- Sprint goal: Trace is a clickable diagram from a symptom to the code; Findings is a triage list you can act on.
- Depends on: S1.
- Status: queued (created; dispatch after dependencies merge)

## Context

trace_view.py prints traces as text lines such as POST /api/strava/sync render → reconcile_workouts render, with nothing clickable. The Findings page lists each finding with every commit since the doc was edited, which is unreadable. Boards: Trace.dc.html and Findings.dc.html.

Design source: docs/design/ui-v2/ (SPEC.md plus one .dc.html mockup per page, exported from the Lookout UI review v2 canvas). Read SPEC.md and the boards named in each ticket before coding; match layout, copy, tokens and behaviour. The boards are mockups, not code to ship: rebuild each page in the site generator (render_site.py and the page modules) and assets/lookout.css and assets/lookout.js.

Invariants: one script (assets/lookout.js, defer); JavaScript may drive interaction but every page shows its content with JavaScript off; POST endpoints stay localhost only with the origin check from #150; human-owned files (features.yaml, decisions.md, the findings review file) change only through explicit user actions; standard library only, except the optional capture extra introduced in S7; placeholders in the boards ([N], [value], [UAT url]) are never shipped as copy.

## Prompts

```
Render each trace as a left to right diagram with diagram_render.py: screen (with the control that starts it when known) → API route → service → called functions → tables, fan-out drawn as one line out, a line across and one arrow into each child, runtime label on every box, the service that matches the symptom as the focal node. Group repeated paths that differ only in the last function (today nine lines from POST /api/strava/sync) into one fan-out. Keep an Open as text list link to the current list. AC: the perf-coach sync trace renders as one diagram with the eight reconcile_workouts children in one fan-out and a second entry point for POST /api/strava/reconcile; geometry lint passes; the text list is still reachable.
---
Make every trace and map box a link: API routes to their entry in the Features or wiki API section, services and functions to the file and line on GitHub at the snapshot sha (from the code index and targets.yaml github), tables to the table section of the project wiki, features to their wiki. Add the side panel from Trace.dc.html for the selected box: kind, name, one-line description, runs on, file, called by, calls, writes, Open code on GitHub and Wiki buttons, related settings, findings and history count. lookout.js swaps the panel on click; without JavaScript the panel shows the focal node. AC: every box on the perf-coach sync trace has a working link; the GitHub link opens the right file and line; the panel lists callers and callees that match the trace graph.
---
Add the symptom field to the Trace page: free text matched against feature labels, wiki one-liners, route names, function names and findings, ranked, showing the matching features as chips and opening the best match. Prefill from the URL query (trace.html?q=...). Without JavaScript the field submits to the same page and the server-side index answers. AC: duplicate activity after sync opens the sync and reconcile trace; training load opens its feature trace; no match shows a helpful empty state with the five most traced features.
---
Build one findings list per project from wiki Debug sections, drift.md and verified contradictions. Each finding gets: stable id, kind (Possible bug, Doc out of date, Code contradicts doc), plain-language title (for example README.md is 12 commits behind the code), one-line detail, feature, since date, up to three biggest commits by changed lines plus the remaining count, file and line links, and a verify snippet when one exists. Store review status in a human-owned vault/projects/<project>/findings-review.yaml written only through a localhost POST /findings/<project>/<id>/confirm or dismiss; dismissed findings are never shown as new again. AC: perf-coach findings have plain titles and at most three commits each; confirm and dismiss write one line each and survive a resync; ids are stable across runs.
---
Rebuild the Findings page to Findings.dc.html: title, counts to triage and confirmed, filter chips by status and kind, feature select, and a table with kind badge, title and detail, feature, since, and Confirm and Dismiss buttons that save without reload. Clicking a row expands it to the three commits, Show N more, open file and compare links. Add Export confirmed as bulk-create file, which writes docs/bulk-create style markdown with one prompt per confirmed finding to the vault inbox and offers it as a download. Without JavaScript all rows are expanded and buttons are forms. AC: the perf-coach Findings page is readable without scrolling through commit lists; filters and counts match findings-review.yaml; the export file follows the bulk-create format with no double quotes inside prompts.
```

## Posted issues

| # | Title | Issue |
|---|---|---|
| 1 | Trace as a diagram | #177 |
| 2 | Clickable boxes and side panel | #178 |
| 3 | Symptom search | #179 |
| 4 | Findings model: plain titles, kinds and review status | #180 |
| 5 | Findings page: triage table, filters and export | #181 |
