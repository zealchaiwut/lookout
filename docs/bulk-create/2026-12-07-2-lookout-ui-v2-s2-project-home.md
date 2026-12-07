# S2 Project home

- Date: 2026-12-07
- Sprint label: sprint-27
- Default labels: lookout, ui-v2, home (plus `backlog`; the `uat` tag is omitted because it collides with the `UAT` state label)
- Sprint goal: Opening a project explains what it does, how it runs, what changed and what to do next.
- Depends on: S1.
- Status: queued (created; dispatch after dependencies merge)

## Context

Today a project opens on the machine-generated situation note: many empty sections, raw manifest diffs and no explanation of what the project does. Board: Main.dc.html. Situation stays reachable from the By code sidebar.

Design source: docs/design/ui-v2/ (SPEC.md plus one .dc.html mockup per page, exported from the Lookout UI review v2 canvas). Read SPEC.md and the boards named in each ticket before coding; match layout, copy, tokens and behaviour. The boards are mockups, not code to ship: rebuild each page in the site generator (render_site.py and the page modules) and assets/lookout.css and assets/lookout.js.

Invariants: one script (assets/lookout.js, defer); JavaScript may drive interaction but every page shows its content with JavaScript off; POST endpoints stay localhost only with the origin check from #150; human-owned files (features.yaml, decisions.md, the findings review file) change only through explicit user actions; standard library only, except the optional capture extra introduced in S7; placeholders in the boards ([N], [value], [UAT url]) are never shipped as copy.

## Prompts

```
Add a project home page per target (site/<project>/index.html) built to Main.dc.html and make it the Overview nav target and the default page when switching project. Header: mono project label with the GitHub repo, title, one-paragraph description taken from the first paragraph under the first heading of the project PRODUCT.md (fallback: README.md, fallback: the capability one-liner), a muted line saying where the description came from, runtime chips from the targets.yaml runtimes block (descriptions only, not glob keys), and a last change chip with the date and linked short sha. AC: perf-coach home shows its PRODUCT.md description and Render, Neon and Mac mini chips; a project without PRODUCT.md or README falls back without errors; the situation page still renders and is linked from By code.
---
Add the Start here panel: up to four numbered actions, the first one accent, computed at render time in this priority: review N suggested features (from features.yaml), triage N findings (from the findings model, S5; until then from drift.md), check N wiki pages that have unverified steps or open questions, fix N missing sources (from the manifest sources block). Each card links to the page that resolves it. Hide the panel when nothing is pending and show a one-line all clear instead. AC: perf-coach shows 151 suggested features first and the missing sources card; counts match the underlying files; a project with nothing pending shows the all clear line.
---
Add the How it runs strip: one box per runtime declared in targets.yaml runtimes, in request order (browser, web, database, worker), each with a short description and what lives there from the code index (screen names for browser, API group and service file counts for web, table names for database, job names for worker), joined by arrows; link Open system diagram to the Diagrams page. Add Main features: one card per confirmed feature with its one-line summary (from the wiki one-liner, fallback the catalog label) and Wiki, Diagram and Trace links that resolve. AC: perf-coach shows four runtime boxes with real counts and five feature cards whose links all resolve; a project without runtimes shows the strip from what the code index found, or hides it.
---
Replace the situation sections with two panels. Data sources: one line per expected source from the manifest (code index, spec pack, commander, brief, sprint history, journal) with a green dot when read or an accent square when missing, and a plain-language cause and fix for each known failure (for example commander not reachable at the configured URL: start Commander then Resync; brief.json not found: health shows unknown until Hermes writes it; spec pack missing API.md: link to create it). Sections with nothing to show are hidden and listed in one muted line. Recent changes: last five entries from history.json (date, title, linked issue or PR range) with a link to the full history. AC: with Commander down the perf-coach home says so with the fix; no section on the home page shows No items found; recent changes match history.json; the board check: screenshot of perf-coach home at 1440 and 390 px attached to the issue next to Main.dc.html.
```

## Posted issues

| # | Title | Issue |
|---|---|---|
| 1 | Project home page replaces situation as the landing page | #166 |
| 2 | Start here: next actions with live counts | #167 |
| 3 | How it runs strip and main features cards | #168 |
| 4 | Data sources panel and recent changes | #169 |
