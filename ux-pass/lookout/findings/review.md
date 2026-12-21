VERDICT: PASS

# B1 Findings, review round 2

Page `/perf-coach/findings/index.html`, base `http://127.0.0.1:9260`, rebuilt with `render_site.py`. Board `Findings.dc.html`. Reviewer did not write the code. No code was changed. Extra evidence is in `rv2/` (`a.png`, `b.png`, plus probe scripts).

## Tests and detector

- `pytest -q tests -x -k "180 or 181 or 134 or 207..212 or site_crawl or render_site or findings"`: 66 passed, 2 skipped, 0 failed. This matches pr.md.
- Detector on the live render (`site/perf-coach/findings/index.html`): 4 hits, the same as Phase 1.
  - `overused-font` (Geist) and `single-font`: false positives. Geist is a SPEC token and three families are loaded.
  - `em-dash-overuse` (141): the count comes from the 83 KB Wiki notes block and the browser title, which are outside this page's scope (trace_view.py is frozen).
  - `numbered-section-markers`: false positive (commit shas and dates).
  - No side-stripe, gradient text or glass hits.

## Measurements

| Check | 1440 JS | 1440 no JS | 390 JS | 390 no JS |
|---|---|---|---|---|
| Console / page errors | none | none | none | none |
| h1 count | 1 | n/a | 1 | n/a |
| Horizontal overflow (scrollWidth vs viewport) | 1440 / 1440 | 1440 / 1440 | 390 / 390 | 390 / 390 |
| Page height | 5417 | 12286 | 11434 | 20703 |
| `.findings-page` width | 1088 | n/a | 358 | n/a |
| Rows collapsed | 38 of 39 (first open) | all open | 38 of 39 | all open |
| `.finding-toggle` buttons | 39 | 39 | 39 | 39 |
| `aria-pressed` chips | 6 | 0 chips visible (hidden) | 6 | 0 visible |
| Confirm / Dismiss | 88x44 each | 79 form buttons visible | 158x44 each, x=33..191 and 199..357, inside the viewport | visible |

- Tab order is shell, then Findings nav, then Resync, then page controls. In the expanded row the order is feature link, Confirm, Dismiss, Show 3 more, Open, Compare. Every stop has a 2px solid outline. Show 3 more, Open and Compare are 44 px high.
- The toggle works from the keyboard: Enter collapsed the open row (`aria-expanded` true to false) and Space reopened it. The toggle is 312x46.5 and shows a pointer cursor.
- Without JS the caret is hidden and the cursor is `default`, but the toggle is still a 23 px focusable `button` that does nothing. Minor, see D1.
- Contrast (Phase 1 token values, tokens unchanged): muted on white 6.66, kind-doc 5.90, link 6.68, ink on white 12.89, on-ink on ink at least 12. All are at least 4.5.
- Touch targets under 44 px, measured on the page:
  - Feature link in each row: 19 px (100x19, 139x19, 89x19).
  - Shell items: brand 40, sidebar tabs "By area / By screen / By code" 36, search input 21 inner, sidebar `summary` 20.
  - The shell items are shared and belong to other work.
- Motion: `.finding-caret` transition is disabled under `prefers-reduced-motion`.

## Phase 1 issues versus current state

| Issue | State |
|---|---|
| P0-1 JS crash | Fixed (sprint 35). No console error, the sink iframe exists, 38 rows collapse. |
| P0-2 actions unreachable, overlap | Fixed. Buttons are visible at 1440 and the table has no inner scroll. Screenshot: title, feature, since and actions are in separate columns. |
| P1-1 phone strip | Fixed. Rows are cards with 44 px full-width Confirm and Dismiss side by side. |
| P1-2 keyboard expand | Fixed. It is a real button with `aria-expanded` and `aria-controls`, and Enter and Space both work. |
| P1-3 chip state | Fixed. `aria-pressed` is present, the chips are hidden without JS, and the groups are labelled. |
| P1-4 "new" pill | Fixed. No pill on to-triage rows. |
| P1-5 hidden evidence | Fixed. The first row opens by default, the others have a visible caret, and without JS all rows are open. |
| P2-1 page length | Not fixed. A reason is recorded (needs a new widget or a data decision). Accepted. |
| P2-2 kind pill | Fixed. It is a pill, scoped to this page. |

No unfixed P0 or P1 lacks a recorded reason. Every pr.md claim I tested is true: the row counts, the 44 px sizes, the single h1, the no-JS behaviour, and the page heights (5417 and 11434, which match "after" in pr.md).

## Defects (none blocking)

- D1 (P3). `.finding-toggle` without JS is a focusable button that does nothing. Fix: `.findings-page:not(.js) .finding-toggle { pointer-events: none }`, or render it as non-focusable text when no JS is present.
- D2 (P3). `.finding-row a[href*=features]` (the Feature link in the row) is 19 px high at both widths. Padding or `min-height: 44px` would fix it. Phase 1 recorded the same thing as an inline link.
- D3 (P3). The detail line still prints ISO dates ("Last edited 2026-08-05"), while the Since column shows "5 Aug". The wording is pinned by test_180.
- D4 (P3). The page is still long: 5.4k px at 1440 and 11.4k px at 390. This is already recorded as not fixed.

## Scores

Critique: 29/40 (Visibility 3, Match 3, Control 2, Consistency 3, Error prevention 3, Recognition 3, Flexibility 2, Aesthetic 3, Recovery 3, Help 4). Phase 1 was 20.

Audit: 16/20 (A11y 3, Performance 2, Responsive 4, Theming 4, Anti-patterns 3). Phase 1 was 11.

No regression found against sprint 35 behaviour (tests 207 to 212 and site_crawl pass).
