VERDICT: FAIL

# B6 Map review, round 1

Page `/perf-coach/map/race-finish-estimate.html`, base http://127.0.0.1:9265, rebuilt with `render_site.py`. Board `Map.dc.html`, SPEC Map row. Evidence: Playwright measures (JS on, 1440 and 390), `shot.py` shots (1440, 390, 1440 no JS), `detect.mjs --json`, pytest.

## Why FAIL
One regression: the single canvas is much wider than the old ones, so more of the diagram is hidden than before the change. The pr.md records the scrolling as "not fixed", but not that it got worse, and at 1440 the board shows the whole diagram.

| Width | Canvas scrollWidth vs visible | Hidden (before, from report) | Hidden (now) |
|---|---|---|---|
| 1440 | 1294 vs 978 (`figure.mp-diagram`) | 782 vs 714, about 9% (one box edge) | about 24% |
| 390 | 1294 vs 356 | 782 vs 356, about 54% | about 72% |

## Defects
1. **D1, regression, P1-2 worse.** Selector `figure.map-diagram.mp-diagram`, canvas inline width about 1294. At 1440 the whole Neon band is cut. Table titles read `RacePredict`, `UserPrefere`, `EconomyCei` in `rv-1440.png`. Edges run off the right edge. At 390 only the Render service column shows. Nothing past it is visible without a sideways swipe, and the Neon band is the page's answer to "what data does this touch". The keyboard-scrollable region and hint are real mitigations, but the layout got wider, not narrower. Fix direction: in `map_layout.py`, allow the lanes above the bands and the band gaps to shrink, or reduce `BOX_W` and the band padding until the canvas fits 978. As an alternative, stack the Neon band under Render below 720 px.
2. **D2, P2, wasted vertical space in the canvas.** The routing lanes above the bands leave about 110 px of empty canvas on top (`rv-1440.png`, y 195 to 300). At 390 the empty top is about 120 px, so the first visible box sits at y 480. The pr.md lists this as a known routing grammar, so it is recorded, but it contradicts the claim "diagram now starts at about 300px". The `figure` does start at y 326 (measured), but its content starts at about 450.
3. **D3, P3, em dash left in copy.** `<title>` is `Map — Race finish estimate — perf-coach — lookout` (`map_view.py` page title). pr.md says em dashes were removed from page titles. Only the h1 and the empty state were fixed. Shared `<title>` builder, so this may belong to the shell; note it.
4. **D4, P3, target sizes under 44.** `a.mp-chip` is 322x36 at 1440. `.mp-filter input` is 40 px high (label 44). pr.md claims "44px high" for picker links, filter, switch and panel links. Picker, switch and panel links do measure at 44 or more. The input and chips do not. `a.shell-brand` is 40 (shared).
5. **D5, P3, band label contrast and size are fine, but bands.** `.mp-band` is `#f5f5f5` (the page grey) on a white frame. The board uses `#f3f4f7` bands. Visually acceptable, so not a fail. Tables are tinted `#eef1f7`-like, which is right.

## Re-check of the P0/P1 list
- P1-1 one diagram: fixed. `.mp-canvas` count 1, 11 boxes, Neon tables carry edges. The `Overview`, `render`, `neon` headings are gone.
- P1-2 clipping: not fixed, worse (D1). Reason recorded in pr.md, but the worsening is not.
- P1-3 surfaces: fixed. Frame `#fff`, boxes `#fff`, bands `#f5f5f5`, tables tinted.
- P1-4 duplicate lists: fixed. Shell `.sidebar` and `.sidebar-toggle` are `display:none` (`:has(.mp)`), the back link is gone, the picker is the only list. At 390 the picker follows the content. Content-first order is sound for a phone.
- P1-5 panel next to diagram: fixed. The panel is directly under the diagram. A click on box 3 updated it ("Selected · function ..."). The panel carries `aria-live="polite"`.
- P2-1 h1: yes, `H1` 44 px at 1440, 34 px at 390 (the board says 40; close).
- P2-2 link colour: blue, from A2.
- P2-4 focus: tab stops show a 2 px accent outline on links. Inputs show a 3 px ring (shell, not `outline`). Not blocking.
- P2-5 labels: 0 text nodes under 12 px (was 17).
- Anti-patterns: no side stripes, no gradient text, no glass. Reduced-motion rule present.

## No JS
Same content and layout as JS (`rv-nojs.png`). Only the view switch is hidden, as before. The diagram, panel, "Also part of" and the picker all render. Pass.

## Tools
- `detect.mjs`: 2 warnings only (Geist overused font and single-font), both known false positives (spec mandates Geist; three families are in use). No em-dash finding now in the body.
- Tests: `pytest -k "map or 176 or 213 or 207..212 or site_crawl or static_site"`: 139 passed, 2 skipped, 3 failed. The 3 failures (`test_static_site__88` ac8 x2, ac10) are all in `/tmp/lookout_dev_failures.txt`. No new failures.
- pr.md claims checked: mostly true (D3 and D4 are the exceptions, as above).

## Scores
Critique, 29/40 (report said 24; pr.md estimates 30). Visibility 3, Match 3, Control 2, Consistency 3, Error prevention 3, Recognition 3, Flexibility 2, Minimalist 3, Recovery 2, Help 3 (the swipe hint helps). The clipped Neon band and top dead space hold it down.

Audit, 15/20. Accessibility 3 (region is focusable and labelled, targets mostly 44), Performance 3, Responsive 2 (72% hidden on phone, D1), Theming 3, Anti-patterns 4 (clean; Geist is mandated).

## To pass
Fix D1: make the canvas fit its container at 1440, or stack the bands below 720 px so nothing important is hidden. Optional: D2, D3, D4.
