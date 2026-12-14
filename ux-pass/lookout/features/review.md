VERDICT: PASS

# Features (B3) review, round 1

Page `/perf-coach/features/index.html`, measured on http://127.0.0.1:9262 after `render_site.py`. Mock: `Features.dc.html` and SPEC. No code was changed by me.

## Checks run
- Tests: `pytest -q tests -x -k "feature or 116 or 157 or 164 or 170 or 172 or 197 or 207..212 or site_crawl"` gave 182 passed, 2 skipped. No new failures.
- Detector: 3 warnings, the same as Phase 1 and all noise (Geist is the mock's font, `single-font` is a false positive because Instrument Serif is loaded, the em dashes are vault data). Nothing new.
- Overflow: scrollWidth 1440 at 1440 and 390 at 390. No horizontal scroll.
- Layout 1440: the detail panel is 534 px wide (was 258). The list is 478 px. The first row sits at y=472 and the "Review queue" heading at y=388 (was 560 and 665). The intro stack is gone.
- Type: the h1 is Instrument Serif 44 px (34 px on phone). The feature title is Instrument Serif 34 px (28 px on phone). Body is Geist 15 px. This matches the mock.
- Contrast, computed from the rendered colours:
  - `.status` / `.badge` to-review `#a63a19` on `#fbeee8`: about 5.5:1.
  - `.fp-keys` and `.tile.off` muted `#4f5d75` on `#f5f5f5`: about 6:1.
  - `.next-area` `#2e5aa8` on paper: about 6:1.
  - The disabled tile is now readable (it was 2.48:1).
- Touch targets, 1440 (pointer, so 40 px is acceptable): Confirm, Merge into, Rename, Dismiss and the inputs are 40 px high. Chips are 40 px.
- Touch targets, 390: the buttons are 44 px and the chips 44 px. Not 44 px: the merge and rename inputs (40 px), "Next area" (83x23), and the `summary` rows (20-23 px).
- Keyboard: Tab order is shell, sidebar, chips, Next area, row, Confirm, Merge input, Merge into, Rename input, and so on. Every stop has a visible 2 px solid outline. Order follows the visual order.
- No JS: all 156 rows and 156 details are present. 604 real POST forms. No overflow at 390 or 1440. The page is 72,446 px tall at 1440 and 103,246 px at 390. That is the recorded P2-7 weight issue, not new (it was 62,633 px, so a little worse).
- pr.md claims: checked each against the diff and the page. All true except P3-4 (see D1).

## Phase 1 P0/P1 status
| Issue | Status |
|---|---|
| P1-1 panel width | Fixed (sprint 35), 534 px now. |
| P1-2 action buttons | Fixed (shared `.btn`, 40 px and 44 px on phone). |
| P1-3 typography | Fixed. |
| P1-4 "candidate" and the serve_site note | Fixed, in the generator and in the JS live update (`lookout.js`). |
| P1-5 shortcuts | Fixed at 1440. See D3 for the no-JS case. |
| P1-6 phone | Fixed. The panel is at y=849 of 1605 (was 1,388 of 1,985). The sidebar no longer precedes it. Picking a row scrolls the panel into view and respects reduced motion. |

No P0/P1 is unfixed. No test fails, no regression was found, and the page keeps all its content without JS.

## Defects (none block)
- **D1 (P3, false claim in pr.md): toast Undo is not 36 px.** pr.md lists "P3-4 toast Undo is 36 px high". The diff has no `.rv-toast` rule, and none exists in `lookout.css`. `features_page.py:505-507` still has the bare 4 px-radius button with no min-size. Either fix it or delete the claim.
- **D2 (P2, dark theme): hard-coded light backgrounds.** `lookout.css` sets `.fp .detail h3 .status.confirmed` and `.fp .badge.confirmed` to background `#e6f2ea`. Their text is `var(--ok)`, which is `#7fd1a0` in dark mode. That gives light green on light green, which is unreadable. Use the existing `--ok-bg` token instead of the literal. The `#f3dcd2` border on `.fp .hint` is also a literal. pr.md P3-1 says the colours are themed, which is only partly true.
- **D3 (P3): shortcut line shown without JS.** `.fp-keys` is `display:block` at 1440 with JS off, where the keys do nothing. Hide it under `:not(.js)`.
- **D4 (P3): small targets on phone.** The merge and rename inputs are 40 px (`.fp .rv input`, only `.btn` gets 44), "Next area" is 23 px, and the `summary` rows ("Where these came from", "All features by area") are 20-23 px. Also `.fp-row .badge` (a pill, not a control) is fine.
- **D5 (P2, recorded, not fixed): page weight and no-JS height.** There are 156 panels and 604 forms. The no-JS page is 72k px at 1440. pr.md records this and asks for a decision. Not a failure.
- **D6 (P3): Merge target is still a free-text input with a datalist.** Recorded in pr.md with a reason (test_170 expects the datalist).

## Scores
### Critique: 32 / 40 (Good)
Visibility 3, match to the real world 3, control 3, consistency 4, error prevention 3, recognition 4 (shortcuts shown), flexibility 3, aesthetic and minimal 4, error recovery 2 (raw server text in the toast is unchanged), help 3.

### Audit: 15 / 20 (Good)
Accessibility 3 (named progressbar, group, regions and focus rings are good; some small targets remain), performance 2 (D5), responsive 3, theming 3 (D2), anti-patterns 4.
