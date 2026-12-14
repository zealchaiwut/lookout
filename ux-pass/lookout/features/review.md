VERDICT: PASS

# Features (B3): review, round 1

Page `/perf-coach/features/index.html` at http://127.0.0.1:9162, rebuilt with `render_site.py` before measuring. Board `Features.dc.html` and SPEC.md. Shots: `shots/rev-1440.png`, `shots/rev-390.png`. Probe: `/tmp/rev_probe.py` plus the phase 1 `measure.py` pointed at 9162.

## Result

All P1 items from report.md are fixed, or partly fixed with a recorded reason. No test fails. The page works without JS. I found no regression. Two P2/P3 defects below are not blockers. One of them makes a pr.md claim untrue.

## Tests

`pytest -q tests/test_170__feature_review_page.py test_172__merge_hints.py test_116__features_home.py test_204__project_url_helper.py`: 29 passed. A `-k` run over the whole `tests` dir stops on `test_109` (`No module named 'requests'`). That is an environment issue, as pr.md says, and unrelated to this page.

## Measured

**1440, JS on**
- No horizontal overflow (scrollWidth 1440). No page errors.
- The panel is 548x497, matching "about 548". Before it was 258. List width is 518.
- Row 1 is at y=429, as claimed.
- The h1 is Instrument Serif 44 px. The feature title is Instrument Serif 34 px. Kind line is mono 12 px.
- Confirm 92x44, Dismiss 91x44, Merge into 112x44, Rename 112x44, both inputs 352x44. All are 44 px.
- The key hint "C confirm · M merge · R rename · D dismiss · J/K next" is visible at 1440 and hidden at 390.
- Chips are 40 px high with `aria-pressed` (true, false, false, false, false). Separator present.
- The old h2 `perf-coach`, the counts line and the serve_site note are gone (`.fp h2`, `.fp-counts` and `.fp-note` return null). No em or en dashes in `main`.
- Contrast from tokens:
  - Badge `#a63a19` on `#fbeee8`: about 5.3:1.
  - Muted `#4f5d75` on white: 6.66.
  - Muted on paper: 6.11.
  - Disabled tile is now muted on paper, with no opacity.
  - Input borders `rgb(170,176,189)` are about 2.1:1 against white, improved from 1.46 but still under 3:1 (non-text).
- Tab order is logical: shell, search, Resync, sidebar tabs and tree, "Review suggestions", then the 5 chips. Every stop shows a 2px accent outline. The search input uses a 3px ink outline style. Tabbing past the chips was not captured. The list rows and action buttons are reached after the chips.

**390, JS on**
- scrollWidth is 390, no overflow.
- Queue is above the sidebar. Detail panel top is at y=739 (claimed 740). It was 1,388 before.
- Confirm and Dismiss are 162x44. Merge, Rename and the inputs are 44 px high.
- Total height is 1,743 px.

**No JS**
- 1440: 7 areas, 156 rows, 156 details, all present and visible. Page is 90,568 px tall (was 62,633; the cards are bigger).
- 390: 100,914 px tall, no overflow.
- Buttons are 44 px high. The content is complete, so the rule is met. The chips are anchors and stay inert, as before.

## Claims in pr.md

| Claim | Check |
|---|---|
| Panel about 548 px | True (548). |
| First row y=430 | True (429). |
| Phone panel y=740 | True (739). |
| Chips "40 px (44 on phone)" | **False.** Chips are 40 px at 390. See D1. |
| "Next area" 32 px | True at 1440 (32). At 390 it is not in the sub-44 list, so it is 44. |
| 44 px actions on desktop and phone | True. |
| Key hint hidden under 800 px | True. |
| Tests 29 passed | True. |
| Partly items (sticky bar, `aria-current`, DOM weight) | Recorded as not done, with reasons. Accepted. |
| HTML 349 KB | Not re-measured. |

## Defects

**D1 (P2): phone chips stay at 40 px, not 44.**
- Selector: `.fp .chip`.
- Evidence: `lookout.css:366` sets `min-height:44px` inside `@media (max-width:800px)`. `lookout.css:371` sets `.fp .chip{min-height:40px}` later, at the same specificity, so it wins. Measured at 390: all 5 chips are 40 px high (122x40, 117x40, 133x40, 117x40, 158x40). The pr.md claim "44 on phone" is false.
- Fix: move the 371 rule above the media block, or add `min-height:44px` to a phone rule that comes after it.

**D2 (P3): missing space in the sources summary.**
- Selector: `.fp-sources summary`, `.fp-src-hint`.
- Evidence: the text reads "7 areas· where they came from" at 1440 and 390 (see both shots). The span starts with " · " but the leading space collapses, so there is no space before the dot.
- Source: `features_page.py:404`.

**D3 (P3): small targets in the sources and all-features disclosures.**
- Selectors: the "All features by area" summary is 23 px high, the nested area summaries are 20 px, the sources summary is 32 px, and the evidence links are 20 px high.
- Evidence: measured at 1440 and 390. The 44 px target is not met for these secondary controls. They are not main actions, and the mock does not specify them.

**D4 (P3): no-JS page height grew by about 45%** (62,633 px to 90,568 px at 1440). `content-visibility:auto` is in place and the content is complete. This is the recorded page-weight follow-up (decision 2), not a regression in function.

## Mock fit

The layout matches the board closely: serif title, lead beside the progress row, chips with a separator, key hint right-aligned, card list beside a card detail with the status badge top right, 44 px button vocabulary and a dashed "not linked yet" tile. The main difference is that the panel sits slightly below the list head instead of beside the filters, which is acceptable.

## Scores

**Critique 31 / 40** (was 24)

| # | Heuristic | Score |
|---|---|---|
| 1 | Visibility of system status | 3 |
| 2 | Match system / real world | 3 |
| 3 | User control and freedom | 3 |
| 4 | Consistency and standards | 4 |
| 5 | Error prevention | 3 |
| 6 | Recognition rather than recall | 3 |
| 7 | Flexibility and efficiency | 3 |
| 8 | Aesthetic and minimalist design | 4 |
| 9 | Error recovery | 2 |
| 10 | Help and documentation | 3 |

**Audit 15 / 20** (was 12)

| # | Dimension | Score |
|---|---|---|
| 1 | Accessibility | 3 |
| 2 | Performance | 2 |
| 3 | Responsive design | 3 |
| 4 | Theming | 4 |
| 5 | Anti-patterns | 3 |

Accessibility is held at 3 by D1 and D3 and by the 2.1:1 input borders. Performance stays at 2 because of the 156 panels and 604 forms.
