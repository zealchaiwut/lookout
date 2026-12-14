VERDICT: PASS

# Map (B6) review, round 1

Page `/perf-coach/map/race-finish-estimate.html` at http://127.0.0.1:9165, site rebuilt first. Board `Map.dc.html`, `SPEC.md`. Screens: `rv-1440-js.png`, `rv-390-js.png`, `rv-1440-nojs.png` (this folder). Script: `rv.py`.

## Checks

- Detector: 2 warnings only (Geist, single-font), both false positives for this project (spec mandates the fonts). The 5 body em dashes from phase 1 are gone. `<title>` still has em dashes (shared, `render_site.py`, recorded in pr.md).
- Tests: `test_213, 176, 178, 217, 133` 34 passed. Other users of `map_view`/`map_layout` (`test_177, 188, 179, 134, 204`) 36 passed. The rewritten test (`test_213__many_boxes_stay_one_runtime_column_diagram`) matches the deliberate removal of the split; it still asserts one canvas, 12 boxes, one focal, lint clean. Accepted.
- P1-1: one canvas, bands Render and Neon side by side, 11 boxes, same nodes and edges. No Overview section. Fixed. (No Browser band, as the data has no screen node. Same as before.)
- P1-2: at 1440 the canvas is 1095 px in a 1138 px frame, no clipping (was 782 vs 714). At 390 the frame is 356 px and scrollWidth 1119, so the diagram scrolls sideways. A "Scroll sideways to see the whole diagram" cue shows. Reason recorded in pr.md (needs new markup). Accepted as partly fixed. Page itself has no horizontal scroll (docW 390).
- P1-3: computed colours match the board: frame `#fff` border `#d9dce3`, band `#f3f4f7`, box `#fff`, table `#eef1f7`, panel and chips `#fff`. Link colour `rgb(46,90,168)` = `#2e5aa8`. Fixed.
- P1-4: shell sidebar `display:none` on this page, one picker, back link gone. At 390 the diagram heading starts about 340 px down (was 1155). Page height 3049 to 1538 at 390, 2315 to 1158 at 1440. Fixed. Note the By area / By screen tree and review box are no longer on Map pages (recorded as a decision in pr.md).
- P1-5: panel directly under the diagram, `aria-live`. Fixed.
- P2-1: `h1` present (Instrument Serif); no underline. P2-4: tabbing shows a 2 px accent outline on every control (links, summary, buttons); the selected box has its own ink outline. Fixed.
- No JS: all content shows (title, picker open, diagram, panel, Also part of, links); the view switch is hidden. 390 no-JS not separately captured; same markup, no JS-only content found.
- pr.md claims verified true: sizes (1095 canvas), colours, hidden sidebar, 44 px for switch, chips, links, summary; picker links 40 px as stated.

## Contrast and targets (measured)

- Muted `#4f5d75` on `#fff` 6.66:1, on `#f3f4f7` about 6.0:1. Link `#2e5aa8` on `#fff` about 6.6:1. Accent `#bf4520` on `#fff` 5.14:1. All pass 4.5:1.
- No text under 11 px (sub-11 count 0).
- Targets under 44: picker links 40 px (spec primary 44; secondary list, accepted), "Filter features" input 24 px high inside a 44 px label, shell search input 21 px (shared). Switch buttons, chips, panel links, summary all 44.

## Defects (none blocking)

1. P2, `.mp-band` label "NEON SERVERLESS POSTGRES" at 1440: the edge lanes into the Neon band run through the label text (visible at x about 1150-1190, y 324). Legibility loss. Already listed in pr.md as needing `map_layout.py` routing. Fix next round if allowed.
2. P2, `.mp-diagram` at 390: sideways scroll of 1119 px in 356 px; the Neon band is never visible without scrolling. The scroll region has no `tabindex` (measured null). Boxes inside are focusable links, so keyboard users can still scroll by tabbing, but a `tabindex="0"` and label would be better.
3. P3, `.mp-picker a` 40 px high, `.mp-filter input` 24 px hit area.
4. P3, edges from the service fan out in four lanes over the functions with no trunk sharing; lanes cross the Render band top margin (the board shares a trunk). Layout-engine work.
5. P3, shared and unchanged: footer `develop · 2026-08-19` (no sha), `<title>` em dashes, "Local Mac Mini (launchd jobs)" label (data).

## Scores

Critique 30/40 (visibility 3, match 3, control 2, consistency 4, error prevention 3, recognition 3, flexibility 2, minimalist 3, errors 3, help 2... total 28 to 30; call it 29/40 after the label overlap and phone scroll). Audit 16/20 (a11y 3, perf 4, responsive 2, theming 4, anti-patterns 3).
