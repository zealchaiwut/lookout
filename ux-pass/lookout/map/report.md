# Map (one feature): Phase 1 diagnosis

Page: `/perf-coach/map/race-finish-estimate.html`. Mock: `docs/design/ui-v2/Map.dc.html`. Rules: `docs/design/ui-v2/SPEC.md` (Map row).
Source: `map_view.py` (`render_map_page` L429, `_canvas` L324, `_diagram` L399, `_panel` L418), `map_layout.py`, `site/assets/lookout.css` L111-188 (`.mp-*`), `site/assets/lookout.js` L348-432 (Map IIFE). Shell and sidebar: `render_site.py`.
Method: headless Chromium measurements (`ux-pass/lookout/map/measure.py`), contrast computed from the real tokens, `detect.mjs --json` on the saved html. No code was changed.

Screenshots (`ux-pass/lookout/map/shots/`): `map-1440.png` (2315 px tall), `map-390.png` (3049 px tall), `map-1440-nojs.png`.

## Scores

### Critique (Nielsen), 24/40, Acceptable

| # | Heuristic | Score | Key issue |
|---|---|---|---|
| 1 | Visibility of system status | 3 | Current feature is marked in the picker and the focal node has an accent border. Selection is shown by an ink outline and a changed panel, but the panel sits below all three diagrams. |
| 2 | Match system / real world | 3 | "Selected · service", "Also part of" read well. Group boxes `render (6)`, `neon (5)` and an "Overview" diagram of two group boxes are system structure, not the operator's question. |
| 3 | User control and freedom | 2 | Focus view and selection have no reset or clear action. The only way out is to pick another box. A long diagram can be scrolled sideways with no hint. |
| 4 | Consistency and standards | 2 | Page title is `h2` (no `h1`). Links are accent orange, the mock uses blue `#2e5aa8`. Surface tokens are used the wrong way round (see P1-3). Two feature lists on one page. |
| 5 | Error prevention | 3 | Hover or focus screenshot preview on Screen boxes is non-destructive. No destructive actions. |
| 6 | Recognition rather than recall | 3 | Picker is grouped by area with the active item inverted. Box kind labels are visible. Runtime band names are real. |
| 7 | Flexibility and efficiency | 2 | Filter field only filters. No keyboard step between boxes, and the picker order matters on a phone because it comes before the diagram. |
| 8 | Aesthetic and minimalist design | 2 | Two feature navigators (app sidebar tree and `.mp-picker`), back link, `map` kicker, then a second kicker and title. On 390 px the diagram starts 1155 px down. |
| 9 | Recover from errors | 2 | Empty state exists (`render_map_empty`, L516) but the page has no state for a diagram too wide for the container beyond a scrollbar. |
| 10 | Help and documentation | 2 | "Also part of" has a helper line. Nothing explains the arrows (calls, reads, writes) or the view switch. |
| | **Total** | **24/40** | |

Anti-patterns verdict: does not read as AI-made. It follows a product spec and a tight token set. `detect.mjs` found 3 warnings: Geist (overused font, but the spec mandates it, false positive for this project), "single font" (false positive, the page uses three families), and 5 em dashes in body text (real, see P3-2).

Cognitive load: 2 checklist failures (single focus: two navigators; progressive disclosure: three stacked diagrams at once). Moderate. The decision point "pick a box" has 6 to 11 visible boxes per diagram, within range.

### Audit, 13/20, Good (weak: responsive, theming)

| # | Dimension | Score | Key finding |
|---|---|---|---|
| 1 | Accessibility | 3 | Contrast fine (below). Edge `svg` have `role="img"` plus `<title>` per path. Focus ring is the default 1px `auto` outline. Link targets 22 px high. Page has no `h1`. |
| 2 | Performance | 3 | One CSS, one JS. Edges are static svg. Lazy screenshots on Screen boxes. Nothing animated. |
| 3 | Responsive | 2 | No horizontal page scroll (docW 390) but diagrams are 782 px wide in a 356 px box, so 54% of every diagram is hidden. Picker and sidebar push content down. |
| 4 | Theming | 2 | `--paper` / `--paper-2` are used opposite to the spec in `.mp-*`. Dark theme tokens exist in `lookout.css` L38+ but the map-specific surfaces rely on that inversion. |
| 5 | Anti-patterns | 3 | Clean. Em dashes and mono labels at 10 px only. |
| | **Total** | **13/20** | |

Contrast (computed): muted `#4f5d75` on `#fff` 6.66:1, on `#f5f5f5` 6.11:1; accent `#bf4520` on `#fff` 5.14:1, on `#f5f5f5` 4.71:1; ink on white well above 7:1. All text passes 4.5:1. The 10 and 11 px mono labels pass contrast but are small (17 text nodes under 12 px).

## Issues, ranked

### P0
None. The page works with and without JavaScript (the view switch is hidden without JS, `lookout.css` L122-123, and the focal box content shows).

### P1

**P1-1. Diagram is split into three stacked sections instead of one runtime-column diagram.**
- Where: `map_view.py` L399-416 (`_diagram`: when `len(f["nodes"]) > MAX_BOXES` it calls `_split` and emits `h3.mp-part` "Overview", "render", "neon", each with its own `_canvas`).
- Evidence: 1440 shot shows an "Overview" of two group boxes (`render (6)`, `neon (5)`), then render, then neon. The Neon band lists 5 tables with no edges (the reads from the service are not drawn there). The mock is one canvas with Browser / Render · web / Neon bands left to right and the focal service in the middle.
- Command: `distill` then `layout`. Page-only (`map_view.py`, `map_layout.py`), no data change: same nodes and edges.
- Shot: `shots/map-1440.png` (y 640 to 1620).

**P1-2. Diagram clipped with no cue; 54% hidden on phone.**
- Where: `.mp-diagram { overflow-x: auto }` (`lookout.css` L126); canvas width is inline `style="width:782px"` from `_canvas` L360.
- Evidence: measured `scrollWidth` 782 vs `clientWidth` 714 at 1440 (the "Get cached performance scores" box is cut at the right edge) and 782 vs 356 at 390 (in `map-390.png` every function box is cut off; edges end at the border).
- Fix direction: size bands to the container, wrap or stack lanes under 640 px, or at least add an edge fade and `tabindex="0"` plus label so the region is scrollable by keyboard.
- Command: `adapt`. Page-only (`lookout.css` `.mp-diagram`, `map_view.py`).
- Shots: `shots/map-1440.png`, `shots/map-390.png`.

**P1-3. Surface tokens inverted against the spec.**
- Where: `lookout.css` L126 `.mp-diagram {background: var(--paper)}`, L128 `.mp-band {background: var(--paper-2)}`, L132 `.mp-box {background: var(--paper)}`, L133 `.mp-table {background: var(--paper-2)}`, L141 `.mp-selected, .mp-also {background: var(--paper)}`.
- Evidence: tokens are `--paper #f5f5f5` (page) and `--paper-2 #ffffff` (surface). So cards, diagram frame and boxes are page grey `#f5f5f5` and the bands are white; the mock has white cards and boxes on a `#f3f4f7` band, and tables `#eef1f7`. In the shot the whole page is grey-on-grey, the band reads as a hole.
- Fix: swap to surface `--paper-2` for cards/boxes; bands need a band tone (`#f3f4f7`, nearest token `--rule-soft #eceef2` or `--kind-doc-bg #eef1f7` for tables).
- Command: `normalize`. Page-only CSS (the `.mp-*` block). Check `.mp-chip` too (no background set, so it takes the card).
- Shot: `shots/map-1440.png`.

**P1-4. Two feature lists and extra chrome ahead of the diagram.**
- Where: shell sidebar `ASIDE.sidebar` (`render_site.py`, shared) with By area / By screen / By code and a "Confirmed · 5" tree, next to `NAV.mp-picker` (`map_view.py` L453) with the same features; plus a `map` kicker, a `← Map — perf-coach` link (L513) and a second kicker `MAP · CALCULATIONS`.
- Evidence: 390 px: diagram heading at y about 1155 of 3049 (38%); picker alone is 14 links. Mock has a single picker and the title is the first thing.
- Fix: on this page hide the shell sidebar or collapse the picker into a `details`/select under 720 px; drop the duplicate kicker.
- Command: `distill`, `adapt`. Sidebar is shared (`render_site.py` shell layout), so any removal must be page-scoped through a body class; the picker and back link are page-only.
- Shots: `shots/map-1440.png`, `shots/map-390.png`.

**P1-5. Selected panel is far from the diagram and not visibly tied to it.**
- Where: `map_view.py` L501-503; `.mp-selected`.
- Evidence: with the three-section layout the "Selected · service" panel is 1,000 px below the render diagram at 1440 and 1,300 px at 390; clicking a box changes text far off screen with no scroll or flash. The mock keeps the panel directly under one diagram.
- Command: `layout` (resolved mostly by P1-1); `clarify` for a status line near the switch. Page-only (`lookout.js` L400-415 for the update).

### P2

**P2-1. No `h1`; title is `h2`.** `map_view.py` L495 (`<h2>`), L513 has no `h1` in the single-feature page (the index page has `h1.mp-title`). Mock uses `h1` 40/1.1 Instrument Serif. Command: `normalize`. Page-only. Also add `border-bottom` underline: the title shows a thin underline in the shot (`.mp-head h2`, likely global `h2` rule in the shell css; shared).

**P2-2. Link colour.** "Open code", "Wiki", "Trace from here" and the "← Map" link render accent orange (`#bf4520`); the spec says link `#2e5aa8` and max 2 accent elements per view. On the page the orange appears on: project switcher, focal box, four links, the review link in the sidebar: 8+ accent elements. Command: `colorize` (or `quieter`). Source is the shell `a` rule in `render_site.py` inline CSS (shared); the mock overrides with `a{color:#2e5aa8}`.

**P2-3. Touch targets under 44 / 40.** Measured at both widths: picker links 220×38, view switch buttons 116×38 and 136×38 (spec: primary controls 44), "Open code" 69×22, "Wiki" 27×22, "Trace from here" 100×22, "← Map" 144×19, filter input 198×24 inside a 40 px label (label fine, input hit area partly the label). `mp-chip` links wrap to 2 to 3 lines so they are tall enough. Command: `adapt`. Page-only for `.mp-links a`, `.mp-switch button`; picker links are `.mp-picker a` (page-only). Shot: `shots/map-390.png`.

**P2-4. Keyboard and focus.** Focus ring is the browser default (`outline: auto 1px`) on every link, including boxes; `.mp-box:focus` only lifts overflow for the preview (`lookout.css` L187). The selected box `.mp-sel` outline (`2px ink`, `lookout.css` L135) is not distinguishable from focus. Boxes are anchors whose click is intercepted (`lookout.js` L408): Enter selects and the real link is lost with no other route to the code (the panel link covers it). Command: `harden`. Page-only (`lookout.css`/`lookout.js` Map block).

**P2-5. Small labels.** 17 text nodes at 10 to 11 px (`.mp-kind`, `.mp-band-label`). The mock uses the same sizes, so this is spec-compliant; at 390 px they are not enlarged. Command: `typeset` (raise to 11/12 in the box). Page-only (`lookout.css` L129, L137).

**P2-6. Layout of the diagram is tall and sparse.** Render band 5 functions in one column, neon band 5 tables in one column with a wide empty right half (shot y 1280 to 1570). Command: `layout`. Page-only (`map_layout.py`).

### P3

- P3-1. `.mp-unused` note "Local Mac Mini (launchd jobs): not used by this feature" is 12 px muted, matches the mock wording ("Mac mini worker: not used by this feature") but uses a different label. `harden`/`clarify`, page-only (`_runtime_labels`, `map_view.py` L271; label comes from targets.yaml, do not change data).
- P3-2. 5 em dashes in body text (`Map — perf-coach`, `Race finish estimate — … connections` in the title and aria labels). `clarify`, page-only (`map_view.py` L513, L358, `<title>`).
- P3-3. Footer reads `develop · — · 2026-08-19`: sha missing (`—`) and no `built` word or time; spec: branch · short sha · built date time. Shared (`render_shell_footer` in `render_site.py`). `clarify`.
- P3-4. Edge colour `--muted` `#4f5d75` vs white 6.66:1 (passes 3:1 non-text); box border `--rule-solid #c9cdd6` vs white is 1.5:1, but boxes also carry text, so not a failure. No action.
- P3-5. Panel kicker "Selected · service" lowercases the kind; consider consistent case with the box label. Page-only.

## Mock differences (every one found)

1. Layout: mock has one picker on the left and the diagram on the right. Page also shows the shell sidebar (By area / By screen / By code, Confirmed · 5, dashed review box) at 1440 and above the page at 390. (shared)
2. Extra elements not in the mock: `map` kicker, `← Map — perf-coach` link, a second `MAP · CALCULATIONS` kicker above the title.
3. Title: mock `h1` 40 px Instrument Serif without underline; page `h2` with a thin underline (rule from the shell, shared).
4. View switch: mock sits right of the title on the same row (it does at 1440); mock tint `#e8eaef` with white active pill and 38 px buttons; page uses `--paper-2` (white) as the track and `--paper` (grey) for the active button, so the active pill is darker than the track. Hidden without JS (acceptable).
5. Diagram: mock is one canvas of runtime bands (Browser, Render · web, Neon · Postgres) with a Screen → API → Service → Table row and a module row; page splits into Overview / render / neon sections, with group boxes. No Browser band; no screen box.
6. Band, box and card colours: mock bands `#f3f4f7`, boxes and cards `#fff`, table boxes `#eef1f7`; page bands white, boxes and cards `#f5f5f5`, tables white (P1-3).
7. Diagram frame: mock `#fff` with `#d9dce3` border; page `#f5f5f5` with `#c9cdd6`.
8. Edges: mock draws a labelled-by-aria arrow per edge with a shared trunk for fan-out; page draws orthogonal rounded edges with the arrow marker, no trunk sharing (4 separate lanes from the service). Neon tables have no edges drawn.
9. Focal node: mock has a 2 px accent border (same on the page).
10. Selected panel: mock has the kind label, name 17 px mono, description and three links in blue; page matches structure but links are orange and the panel is far below the diagram.
11. Also part of: same copy, chips with `→` (match). The page chips wrap to 3 lines because names are long; mock chips are single line.
12. Picker: mock groups are mono 12 px uppercase labels with links 14 px, active item ink on white; page matches but also shows the "Filter features" field on a grey surface and a different list (all features of the project, 8 on the page).
13. Footer: mock `develop · 4af9811951e6 · built 2026-12-07 12:29`; page `develop · — · 2026-08-19`.
14. Unused runtime note: mock "Mac mini worker: not used by this feature"; page "Local Mac Mini (launchd jobs): not used by this feature".
15. Responsive: the mock has no phone variant; on 390 px the page clips the diagram (P1-2).

## Recommended order

1. `normalize`: P1-3, P2-1, P2-2 (tokens, `h1`, link colour).
2. `distill` + `layout`: P1-1, P1-4, P1-5, P2-6.
3. `adapt`: P1-2, P2-3.
4. `harden`: P2-4.
5. `typeset`, `clarify`: P2-5, P3.
6. `polish` last.

Shared files touched by these fixes: `render_site.py` (shell sidebar, footer, global `a` and `h2` rules). Everything else is in `map_view.py`, `map_layout.py` and the `.mp-*` block of `site/assets/lookout.css` plus the Map block of `lookout.js`.
