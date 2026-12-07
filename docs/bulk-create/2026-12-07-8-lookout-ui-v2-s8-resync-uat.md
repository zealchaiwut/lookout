# S8 Resync panel, nightly and full UAT

- Date: 2026-12-07
- Sprint label: sprint-33
- Default labels: lookout, ui-v2, resync, uat (plus `backlog`; the `uat` tag is omitted because it collides with the `UAT` state label)
- Sprint goal: Resync is one clear panel with live progress, the nightly run includes capture, and the whole site matches the canvas.
- Depends on: S2, S3, S4, S5, S6, S7.
- Status: queued (created; dispatch after dependencies merge)

## Context

serve_site.py has POST /resync and /resync/<project>. Board: Resync.dc.html. This sprint closes UI v2.

Design source: docs/design/ui-v2/ (SPEC.md plus one .dc.html mockup per page, exported from the Lookout UI review v2 canvas). Read SPEC.md and the boards named in each ticket before coding; match layout, copy, tokens and behaviour. The boards are mockups, not code to ship: rebuild each page in the site generator (render_site.py and the page modules) and assets/lookout.css and assets/lookout.js.

Invariants: one script (assets/lookout.js, defer); JavaScript may drive interaction but every page shows its content with JavaScript off; POST endpoints stay localhost only with the origin check from #150; human-owned files (features.yaml, decisions.md, the findings review file) change only through explicit user actions; standard library only, except the optional capture extra introduced in S7; placeholders in the boards ([N], [value], [UAT url]) are never shipped as copy.

## Prompts

```
Build the Resync slide-over panel to Resync.dc.html, opened from the header button on every page: scope (this project with time estimate, all projects), options (Capture screens from UAT with the sign-in state box and Log in to UAT, Desktop and phone sizes, Run LLM steps off by default), Start button, and a step list (Pull latest code, Read the code index, Features and graphs, Capture screens from UAT, Diagrams, Wiki and findings, Build the site) with live state and notes such as 14 of 22 shots. serve_site runs the steps in a background thread and exposes GET /resync/status for polling; a failed step is marked, the rest continue, and the failure is written to the manifest so the project home Data sources panel explains it. Without JavaScript the panel is a page with the same form and a status page that refreshes. AC: a perf-coach resync from the panel shows each step progress and finishes with the site reloaded; an expired session marks capture as needs login with the Log in button and the other steps still complete; two resyncs cannot run at once.
---
Make bin/lookout --all run capture for every target with a uat block when the token env var is set or a valid session exists, and skip it with a recorded reason otherwise. LLM steps stay off unless LOOKOUT_LLM=1. Record per-target capture results in vault/sweep-status.md. AC: a nightly run with the token set captures perf-coach without any window; without token or session it records skipped: needs login and the sweep still succeeds; zero LLM tokens when LOOKOUT_LLM is unset.
---
On the Mac mini, build and serve the site for all five targets and compare every page with its board in docs/design/ui-v2: Main, Features, Screens, Wiki, Diagrams, Map, Trace, Findings, Resync. For each page attach to the issue a screenshot at 1440 px and 390 px, one with JavaScript off, and a list of differences from the board. Fix differences that are bugs within this ticket; list intended differences with the reason. Check every nav link and every link on the perf-coach pages for 404s with a crawler script. AC: screenshots for all pages are attached; no 404 on any target; no placeholder text from the boards appears; contrast lint passes; the issue ends with a short list of follow-ups, if any, ready to become a sprint.
```

## Posted issues

| # | Title | Issue |
|---|---|---|
| 1 | Resync panel with live progress | #189 |
| 2 | Nightly run includes capture | #190 |
| 3 | Full UAT against the canvas | #191 |
