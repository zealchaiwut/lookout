# B6 Map: PR notes

Page `/perf-coach/map/race-finish-estimate.html`. Files: `map_view.py`, `map_layout.py` (BOX_W 176 to 152), `site/assets/lookout.css` (`/* ux:map */` block, and the stale `.mp-kind` 11px line removed from the A4 block), `tests/test_213__map_layers_lanes_labels.py`.

| View | Before | After |
|---|---|---|
| 1440 | ![](before/map-1440.png) | ![](after/map-1440.png) |
| 390 | ![](before/map-390.png) | ![](after/map-390.png) |
| 1440 no JS | ![](before/map-1440-nojs.png) | ![](after/map-1440-nojs.png) |

## Fixed
- P1-1 one diagram: the Overview / render / neon split is removed (`_split` deleted); all boxes are one canvas of runtime bands. The Neon tables now carry their edges. Same nodes and edges, no data change.
- P1-2 clipping: the diagram is a focusable scroll region (`tabindex=0`, `role=region`, label) with the A4 edge shadow cue, plus a phone-only line "Swipe sideways to see the whole diagram." Narrower boxes (152) shave width. Still wider than the container on purpose (see below).
- P1-3 surfaces: already corrected by A2/A4 (cards, boxes white, tables tinted). Added `.mp-chip` surface and a clearer view-switch track and active pill.
- P1-4 duplicate lists: the shell feature sidebar and Features button are hidden on Map pages (`:has(.mp)`), leaving the single picker. The back link is removed. On phone the picker moves below the content so the diagram comes first (diagram now starts at about 300px instead of 1155px).
- P1-5 panel tied to diagram: with one canvas the panel sits directly under it; `aria-live="polite"` announces selection changes.
- P2-1 one h1: already present (`h1.mp-title`) before this pass; the index and empty-state titles lost an em dash.
- P2-2 link colour: already blue via A2 (`--link`); only the active picker item needed its on-ink colour restored.
- P2-3 targets: picker links, filter, view switch buttons and panel links are 44px high.
- P2-4 focus: boxes get the accent focus ring; a selected and focused box shows both ring and ink halo.
- P2-5 labels: box kind and band labels raised to 12px, unused note to 13px.
- P2-6 sparse layout: improved by the single canvas and narrower boxes; Render and Neon now share one row.
- P3-2 em dashes: removed from page titles and the overview heading.
- Reduced motion rule added (no transitions on boxes and edges).

## Already fixed by sprint 35 / A-packages
Surface tokens, link colour, h1, diagram scroll shadow, 44px inline link targets on phone.

## Not fixed
- Diagram still scrolls sideways on phone (940px canvas in a 356px frame). The hint and keyboard-scrollable region are the mitigation. It fits at 1440 (see Round 2).
- The skip-layer edge lanes above the bands make the top of the canvas tall; they are the existing routing grammar (test_213) and were left alone.
- P3-1 unused runtime label ("Local Mac Mini (launchd jobs)") comes from targets.yaml data. P3-3 footer sha is shared shell code. Not touched.
- Box click still intercepts the link (selection first); the panel link is the route to code.

## Score estimate
Critique about 30/40 (from 24), audit about 16/20 (from 13).

## Tests
`pytest -k "map or 176 or 213 or 207..212 or site_crawl or static_site"`: 139 passed. 3 failures, all in the known list (test_static_site__88 ac8 x2, ac10). Test changed: `test_213__above_nine_boxes_...` now asserts one canvas instead of the Overview split (the split is what this package removes).

## Round 2 (review FAIL fixes)
- D1 fixed: the canvas was 1262px, wider than before the change. Tightened map_layout constants only (BOX_W 152 to 120, BAND_PAD 18 to 10, GAP_PAD 14 to 6, CH_STEP 14 to 8, LANE_STEP 14 to 10, LANE_TOP 14 to 8, MARGIN 16 to 4). Canvas is now 940px, inside the 978px frame at 1440, so nothing scrolls there and the Neon band is whole. Routing grammar is unchanged (own lane per edge, no shared segments); test_213 passes. Some long table names still wrap mid-word (`RacePredicti/on`); no text is cut. At 390 the canvas still scrolls sideways (940 vs 356, about 62% hidden, was 72% in round 1 and 54% before the change); the hint and focusable region stay. Stacking the Neon band under Render on phone would need a different layout and is not done.
- D2 improved only: lane and margin constants cut the empty top by about 40px. The lanes above the bands remain (one lane per skip-layer edge, test_213 grammar).
- D3 not changed: the `<title>` em dash comes from the shared builder (`render_site.py` write_tab, `{title} — {proj} — lookout`, used by every page). Belongs to the shell; recorded.
- D4 fixed: `.mp-chip` and `.mp-filter input` now `min-height: 44px`. `a.shell-brand` (40) is shared.
- D5 no change (board band tint is close enough).

## Remaining
- Phone still scrolls the diagram sideways.
- Shared title em dash (D3).

## Needs a decision
- Accept a scrolling diagram on phone, or approve a stacked or scaled layout in map_layout.py?
- Hiding the shell sidebar on Map pages relies on `:has()`; fine for current browsers, otherwise add a body class in render_site.py (shared).
- The Trace result-injection glue fix is not approved; nothing done here.
