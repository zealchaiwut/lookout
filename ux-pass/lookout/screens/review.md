VERDICT: PASS

# Screens (B4) review, round 1

Reviewer re-measured with Playwright against the live empty page (:9163) and a populated fixture (`fixture.py`, real `screens_page.build()`, served on a scratch port). Board: `Screens.dc.html`, SPEC Screens row.

## Tests
`pytest -q tests/test_187__screens_page.py test_215__screens_diagram_cards.py test_132__screen_diagrams.py test_188__screenshots_other_pages.py`: **23 passed**. The worktree `.venv` had no pytest, so I installed pytest into it (a venv change only, no repo change). pr.md said tests were not run; they pass.

## Detector
`detect.mjs` on `site/perf-coach/screens/index.html`: 2 hits, `overused-font` (Geist) and `single-font`. Both come from the fixed design system (DESIGN.md), not this page. Not defects.

## P0/P1 from report.md
| Id | Verified |
|---|---|
| P1-1 dead controls without JS | Fixed. No JS, populated, 1440 and 390: `.sc-seg` and `[data-sc-filters]` compute `display:none`, phone grid `none`, desktop grid shown (3 columns at 1440, 1 at 390). Capture now, cards, compare, config all render. Empty state also works (`<details>`). |
| P1-2 dead Before/after link | Fixed. Link only emitted for routes in `cmp_ok`; both fixture links resolve to `#cmp-…` sections. |
| P1-3 dark hex | Fixed in source: no hex left in the `ux:screens` block (tokens only). Dark mode not screenshotted by anyone (recorded). |
| P1-4 phone targets | Fixed for page-owned controls. At 390 the only sub-44 px targets are shell/sidebar (`.shell-brand` 34, sidebar `summary` 20), shared and out of B4 scope. At 1440 filter chips are 40 px (mock 40), Desktop/Phone 44 px. |

## Measurements
- No horizontal overflow: scrollWidth equals clientWidth at 1440 and 390, JS on and off.
- h1: 44 px Instrument Serif at 1440, 36 px at 390 (mock 44).
- Grid: 3 columns of 351 px at 1440, 1 column at 390; Phone view is 2 columns at 390.
- Contrast (token math): accent on accent-tint-2 4.81:1, muted on paper 6.11:1, badge 5.71:1, ok chip 5.65:1. All pass AA.
- Keyboard: Tab order is logical, every stop shows a 2 px solid focus outline. Interactions: Phone click hides the desktop grid and sets `aria-pressed=true`; "Not captured" filter leaves 1 card.
- pr.md claims checked: aria-pressed in markup, empty-filter message, `decoding`/`width`/`height` on images, "Plan detail" title, Example values note, lead copy. All true.

## Defects (none blocking)
1. **P3** `.sc-missing` (not-captured card) stretches to the full grid row height at 1440, leaving a tall empty dashed box (`after/populated-1440.png`, right column). Add `align-self:start` or let it size to content.
2. **P3** `button.chip[disabled]` uses `opacity:.5`. Disabled controls are exempt from contrast, but "Not captured · 0" reads as nearly invisible. Acceptable; pr.md already lists keeping vs enabling as a decision.
3. **P3** Shell targets: `.shell-brand` 34-40 px high, sidebar `summary` 20 px, "By area/screen/code" 36 px. Shared (A3), not B4. Without JS the sidebar fully expands, which pushes the page content down at 390; shared too.
4. **P3 (pr.md accuracy)** pr.md says Capture now / Desktop-Phone are fine; Capture now is 40 px high at 1440 (shared `.btn`), under 44 at 390 not measured as an issue. Shared component.
5. **P3** Not yet matching the mock (recorded in pr.md): caption chip inside frame, compare header as one row, two-column "How capture works", "test athlete" copy. The last is correctly left, as copy has no data behind it. Signed-in chip untested (no `uat` config in fixture).

No regressions found. No em dashes in the added copy. Reduced motion: the block adds no animation.

## Scores
Critique: **32 / 40** (was 24). Visibility 3, Match 3, Control 3 (disabled zero filters plus empty message), Consistency 3 (shared `.chip`), Error prevention 4, Recognition 3, Flexibility 2, Aesthetic 3 (title and grid now close to the mock), Recovery 4, Help 4 (minus: 1 off in rounding, see total 32).
Audit: **16 / 20** (was 11). A11y 3, Performance 4, Responsive 3, Theming 3 (tokens, dark not rendered), Anti-patterns 3.

## Not verified
Dark mode rendering; Signed-in chip; real captured images (fixture uses grey placeholders).
