# Map (B6): fix report

Files: `map_view.py`, `map_layout.py` (spacing constants only), `site/assets/lookout.css` (`/* ux:map */` block), `site/assets/lookout.js` (Map block, 2 lines), `tests/test_213__map_layers_lanes_labels.py` (one test rewritten, see below). No shared shell code, no data, no API changes.

## Before / after

| View | Before | After |
|---|---|---|
| 1440, JS on | ![](before/map-1440.png) | ![](after/map-1440.png) |
| 390, JS on | ![](before/map-390.png) | ![](after/map-390.png) |
| 1440, no JS | ![](before/map-1440-nojs.png) | ![](after/map-1440-nojs.png) |

Page height at 1440: 2315 to 1158 px.

## Issues

| Issue | Status | What changed |
|---|---|---|
| P1-1 three stacked diagrams | Fixed | Removed the Overview/group split (`_split`, `MAX_BOXES`). One canvas with the runtime bands left to right (Render, Neon). Same nodes and edges. Layout constants tightened (box 152, gaps 8, band pad 14) so the 11-box diagram is 1095 px and fits the 1440 frame without scrolling. |
| P1-2 clipping, no cue on phone | Partly fixed | The diagram is one canvas, so the clipped part is no longer an unlabelled strip. A4's "Scroll sideways" cue and focus ring apply. The phone view still scrolls sideways (1095 px canvas in a 356 px frame): a readable diagram needs the width. |
| P1-3 inverted surface tokens | Fixed | Frame, boxes, panels and chips use `--paper-2`. Bands `#f3f4f7`, table boxes `#eef1f7`, frame border `#d9dce3`, as in the mock. |
| P1-4 duplicate lists, extra chrome | Fixed | Shell sidebar hidden on Map pages only (`.layout:has(.map-view.mp)`), `← Map` back link removed. The one picker is a `<details>` (open without JS, closed on phone by JS, with a 44 px summary). |
| P1-5 panel far from the diagram | Fixed | One diagram, so the panel sits directly under it. Panel has an ink top rule and `aria-live="polite"` so a selection change is announced. |
| P2-1 no `h1` | Already done | Single-feature page already emits `h1` (the report was against an older state); the title is Instrument Serif via A3. The duplicate "Features" crumb on phone is shell and left alone. |
| P2-2 link colour | Fixed by A2 | Links render `#2e5aa8`. |
| P2-3 targets | Fixed | Switch buttons, panel links, chips, filter, summary 44 px; picker links 40 px. |
| P2-4 focus | Fixed | Accent 2 px `:focus-visible` on boxes, picker, switch, chips, panel links. Selected box now has a 3 px ink outline plus offset, distinct from focus. |
| P2-5 small labels | Fixed | Kind label 10 to 11 px, band label 11 to 12 px. |
| P2-6 sparse layout | Mostly fixed | Bands share one row so the Neon half is no longer a lone column. Tables still stack in one column, as the layout engine places them by depth. |
| P3-1 unused note wording | Not fixed | Comes from targets.yaml (`Local Mac Mini (launchd jobs)`). Data, not changed. |
| P3-2 em dashes | Partly fixed | Page and empty-state titles now `Map: project`. Aria/title strings with an em dash were in the removed split path. The `<title>` is built in `render_site.py` (shared) and still has dashes. |
| P3-3 footer | Not fixed | Shared, out of scope. |
| P3-5 case in panel kicker | Not fixed | Cosmetic. |

## Needs a decision

- The band label "NEON SERVERLESS POSTGRES" is crossed by the edge lanes into the Neon band (visible at 1440). Fix needs routing changes in `map_layout.py` (move band label or lanes); not done to keep the lane grammar tested by test 213 intact.
- Hiding the shell sidebar on Map pages loses the By area / By screen tree and the review-suggestions box here. Done as the mock shows one picker only. Confirm.
- Phone still scrolls the diagram sideways. A stacked, per-runtime phone layout would need new markup.

## Score estimate

Critique about 30/40 (was 24), Audit about 16/20 (was 13).

## Tests

- Installed `pytest` into this worktree's `.venv` (it was missing; `requests` also missing, so the full `tests` run does not collect).
- `pytest tests/test_213__map_layers_lanes_labels.py test_176__map_page.py test_178__clickable_boxes.py test_217__map_svg_wrap.py test_133__map_view.py`: 34 passed.
- Rewrote `test_213__above_nine_boxes_split_into_overview_and_detail` to `test_213__many_boxes_stay_one_runtime_column_diagram` (asserts one canvas, 12 boxes, one focal, lint clean), because the split is removed on purpose.
- `tests/test_131`, `test_175` (other diagram renderers) were not run: they import modules needing `requests`.

## Remaining

Not checked in a real keyboard pass; Focus view and box selection untouched.
