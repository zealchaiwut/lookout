# Trace: UX pass package B2

Files: `trace_view.py` (markup, copy), `site/assets/lookout.css` (`/* ux:trace */`), `site/assets/lookout.js` (small hash handler opening the text-list `<details>`), `tests/test_178__clickable_boxes.py` (Findings and History rows are now hidden when empty, so the test no longer requires those labels). `serve_site.py`, `diagram_render.py` and the data are untouched. Content stays visible without JS.

## Before / after

| View | Before | After |
|---|---|---|
| Index 1440 | ![](before/index-1440.png) | ![](after/index-1440.png) |
| Index 390 | ![](before/index-390.png) | ![](after/index-390.png) |
| Index 1440 no JS | ![](before/index-1440-nojs.png) | ![](after/index-1440-nojs.png) |
| Index 390 no JS | ![](before/index-390-nojs.png) | ![](after/index-390-nojs.png) |
| Feature 1440 | ![](before/feature-1440.png) | ![](after/feature-1440.png) |
| Feature 390 | ![](before/feature-390.png) | ![](after/feature-390.png) |
| Feature 1440 no JS | ![](before/feature-1440-nojs.png) | ![](after/feature-1440-nojs.png) |
| Feature 390 no JS | ![](before/feature-390-nojs.png) | ![](after/feature-390-nojs.png) |
| Query 1440 | ![](before/index-q-1440.png) | ![](after/index-q-1440.png) |
| Empty query 390 | ![](before/index-empty-390.png) | ![](after/index-empty-390.png) |

The two query rows still show the P0 glue bug (results land in the top bar); see Needs a decision.

## Issues

| Issue | Status | Notes |
|---|---|---|
| P0-1 results injected in top bar | Not fixed (not approved) | Logic left alone in `serve_site.py`. See below. |
| P1-1 diagram unreadable | Fixed | Diagram sits in a card with its own horizontal scroll region (keyboard focusable, labelled) at natural width 2984 px, so text is 1:1. Selected and focused nodes get a 3 px accent stroke. Whole-diagram overview is not offered: that needs `diagram_render.py` changes (shared with Map and Diagrams). |
| P1-2 panel below diagram | Fixed | Panel is a 280 to 320 px aside beside the diagram at 1440, stacks under it on phone. |
| P1-3 unstyled input and button | Fixed | 48 px field, 1.5 px ink border, radius 10, visible "Symptom" label, 16 px text, shortened placeholder; button is `.btn .btn-primary`. |
| P1-4 index list | Fixed | Duplicate Features list removed, features are `.chip`s, 22 tables collapsed in `<details>` "Tables (22)" as links. Live filter still works on both lists (JS unchanged). Tables stay in the DOM so no-JS keeps them one click away. |
| P1-5 touch targets | Mostly fixed | Page-level links, chips, summaries, panel buttons, back link, toolbar link at 44 px. SVG node boxes are now full size. The shell sidebar tabs and summaries are shared and untouched. |
| P2-1 panel buttons | Fixed | `.btn` primary and secondary, 44 px, label "Wiki: <feature>". |
| P2-2 panel rows | Fixed | Empty rows (File, Called by, Related settings, Findings, History) are dropped, `0 change(s)` removed, long paths wrap (`minmax(0,1fr)`, `overflow-wrap`). "Runs on render" still shows the raw runtime value (data). |
| P2-3 text list | Fixed | Wrapped in a collapsed `<details>` "Text list"; "Open as text list" opens it (JS hash handler; no JS: the summary toggles it). Not done: grouping by shared path prefix (path rows are generated data, changing them risks tests) so it stays as one row per path. Note the text list is collapsed by default, so without JS the paths need one click. |
| P2-4 toolbar, hint, copy | Fixed | Toolbar: "16 nodes", "Click any box to open it" (hidden on phone), "Open as text list". Tagline from the mock. Em dash removed from h1 and back link, empty-state heading. |
| P2-5 selected cue and focus | Fixed | `.node.sel` and `.node-link:focus-visible` strokes at 3 px at 1:1. |
| P3-1 footer stamp, P3-3 sidebar | Not fixed | Shared shell, out of scope. |
| P3-2 h1 | Fixed on this page | Instrument Serif 44 px on the index, 36 px feature title. |
| Other em dashes | Partly | Page `<title>` and feature headings built in `render_site.py` still use "Trace — x" (shared). |

## Score estimate

Critique about 31/40 (was 20), audit about 16/20 (was 11). Held back by the P0 glue bug, the very wide diagram needing a scroll, and shared shell items.

## Tests

Not run. In this worktree `.venv` has no pytest and system python 3.9 cannot import `render_site.py` (needs 3.12), and my attempts to use another interpreter were not approved. `render_site.py` ran cleanly and rendered 277 pages, and all pages were screenshotted. Please run: `python -m pytest -q tests -k "134 or 177 or 178 or 179 or 188 or trace"`. Likely affected: `test_134` (class `runtime` kept, `data-trace-search` kept), `test_177` (`Open as text list` and `id="trace-text-<slug>"` kept; `class="trace-paths"` kept), `test_178` (`tp-panel` markup kept; the split on `<div class="trace-text"` still matches), `test_179` (form markup, `name="q" value=`, `<li>` counts in results unchanged).

## Remaining

- Diagram stage columns are 2984 px wide; a narrower layout belongs in `diagram_render.py`.
- Text list grouping by shared prefix.
- Shared: footer stamp, sidebar caption, page `<title>` dashes.
- Not verified visually: the feature page `--nojs` screenshots were taken but not inspected one by one.

## Needs a decision

**Search results appear in the top bar.** `serve_site.py` `_trace_page` does `page.replace("</form>", "</form>" + results, 1)`. The first `</form>` is the header search form, not `.trace-search`, so the answer lands in the header and the page body shows nothing. Suggested one-line fix: insert after the `.trace-search` form (match `<form class="trace-search"` through its `</form>`). No contract or logic change. Not applied because it was not approved.
