VERDICT: PASS

# B6 Map review, round 2

Page `/perf-coach/map/race-finish-estimate.html`, base http://127.0.0.1:9265, site rebuilt with `render_site.py`. Board `Map.dc.html`, SPEC Map row. Evidence: Playwright measures (`/tmp/rv2m.py`, JS on, 1440 and 390, 14 Tab stops, box click, view switch), `shot.py` shots (`shots/rv2-1440.png`, `rv2-390.png`, `rv2-1440-nojs.png`, `rv2-390-nojs.png`), `detect.mjs --json`, pytest.

## Why PASS
Round 1 D1 is fixed: canvas is 940 px inside a 978 px frame at 1440, so `figure.mp-diagram` has scrollWidth 978 = clientWidth 978 (nothing hidden, the whole Neon band is visible). Every P0/P1 of report.md is either fixed or has a recorded reason (phone scroll). No test is new-failing. No-JS page keeps the full diagram, panel and picker. No regression found.

## Re-check of report.md P1/P2
- P1-1 one diagram: fixed. One `.mp-canvas` (`width:940px;height:472px`), no Overview/render/neon headings, Neon tables have edges.
- P1-2 clipping: fixed at 1440 (978 vs 978). At 390 still 972 vs 356, about 63% hidden. Recorded in pr.md "Not fixed" and "Needs a decision" with mitigations that I verified: `tabindex=0`, `role=region`, `aria-label="Race finish estimate diagram, scrolls sideways when wide"`, right-edge shadow cue, visible line "Swipe sideways to see the whole diagram." Accepted as a recorded reason; the owner should still decide on a stacked phone layout.
- P1-3 surfaces: fixed (white frame, boxes and cards; tinted tables; grey bands).
- P1-4 duplicate lists: fixed. `.sidebar` and `.sidebar-toggle` are `display:none` on Map; one picker; back link gone. At 390 the figure starts at y 326 (was 1155), picker follows content.
- P1-5 panel tie: fixed. Panel is directly under the diagram; `.mp-selected` has `aria-live`. Clicking box 3 changed the panel to "Selected · function Live race estimate computation", one `.mp-sel`. "Focus on selected" shows 11 boxes, no error.
- P2-1 h1: `H1` 44 px at 1440, 34 px at 390 (board 40). P2-2 link colour: blue. P2-5: `sub12` = 0 text nodes under 12 px.
- P2-3 targets: no map control under 44 px. Remaining under 44: `a.shell-brand` 67x40 (shared), the search input 21 px high inside the shell search label (shared). Chips and filter input are now 44.
- P2-4 focus: tab stops show a 2 px solid accent outline (`rgb(191,69,32)`) on every link. The shell inputs show only a 3 px colour change (`outline-style: none`), shared, not blocking.
- P2-6 sparse layout: improved. Render and Neon share one row at 1440.
- Em dashes: none in visible copy. `<title>` still `Map — Race finish estimate — perf-coach — lookout` (shared builder, recorded as D3).

## Tests
`pytest -q tests -k "map or 176 or 213 or test_207..212 or site_crawl or static_site"`: 139 passed, 2 skipped, 3 failed. The 3 failures (`test_static_site__88` ac8 x2, ac10) are all in `/tmp/lookout_dev_failures.txt`. No new failures. `detect.mjs`: 2 warnings only (Geist overused, single-font false positive: spec fonts); no side-stripe, gradient text or glass findings.

## No JS
`rv2-1440-nojs.png` and `rv2-390-nojs.png`: identical diagram, panel, chips and picker; only the view switch is hidden. Content complete.

## Remaining defects (none blocking)
1. **R1, P2, edge crosses the band label.** `.mp-band` "NEON SERVERLESS POSTGRES" (1440 shot, x about 1067, y 258 to 342): the vertical edge to `SummaryCache` runs through the label between "SERVERLESS" and "POSTGRES". Also the top skip-layer lanes stack over the band tops. Fix in `map_layout.py` routing or by giving the band label a surface-coloured background.
2. **R2, P2, table names wrap mid-word.** `.mp-table` at BOX_W 120: `RacePredicti/on`, `UserPreferen/ces`, `EconomyCeili/ngSnapshot` (1440 shot). The text is not cut, but reads poorly. Fix: `overflow-wrap:anywhere` is what it uses now; give tables a wider box or break at capitals.
3. **R3, P2, phone diagram still scrolls** (63% hidden at 390; only the Render column is visible). Recorded in pr.md; needs a stacked-band layout in `map_layout.py` and the owner's approval.
4. **R4, P3, empty top of canvas.** Lanes above the bands leave about 110 px (1440 y 195 to 300); first box at y 318 (1440) and 451 (390). Recorded as grammar of test_213.
5. **R5, P3, board has a Browser band with a Screen box**; the page has none for this feature (no screen data). Not fixable without data. Also the unused-runtime label and footer sha (`develop · 2026-08-19`, no sha or "built") are data/shell, recorded.
6. **R6, P3, shared:** `<title>` em dash, `a.shell-brand` 40 px, shell input focus ring.

## Scores
Critique 30/40 (visibility 3, match 3, control 2, consistency 3, error prevention 3, recognition 3, efficiency 2, minimalism 3, recovery 3, help 2... total 30 after round 1 minus 0). Rationale for the 2s: no way to clear focus view other than the switch; arrows and view switch still unexplained.
Audit 16/20 (accessibility 4, performance 3, responsive 2 for the phone scroll, theming 4, anti-patterns 3).
The pr.md estimate (30/40, 16/20) is accurate.

## pr.md claims checked
True: single canvas, 940 vs 978 at 1440, sidebar hidden via `:has(.mp)`, diagram at about y 326 on phone (the board-first claim is "about 300"; box content starts at 451), 44 px chips and filter, no sub-12 px text, test_213 changed to one canvas, 139 passed with 3 known failures. Honest "Not fixed" list. The "RacePredicti/on" wrap is disclosed, the label/edge collision (R1) is not.
