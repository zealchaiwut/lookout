# Features (B3): fix report

Board: `docs/design/ui-v2/Features.dc.html`. Page CSS is between `/* ux:features */` markers in `site/assets/lookout.css`. Markup in `features_page.py`, two small JS edits in `site/assets/lookout.js`. No backend, API, vault, `serve_site.py` or `trace_view.py` change.

## Before / after

| View | Before | After |
|---|---|---|
| 1440, JS on | ![](before/features-1440.png) | ![](after/features-1440.png) |
| 390, JS on | ![](before/features-390.png) | ![](after/features-390.png) |
| 1440, no JS | ![](before/features-1440-nojs.png) | ![](after/features-1440-nojs.png) |

## Issues

| Issue | Status | What was done |
|---|---|---|
| P1-1 panel 258 px | Fixed | List `minmax(18rem,32.5rem)`, panel `1fr` (about 548 px at 1440); `.fp` was already exempt from the 72ch cap (A3). Card surface, 12 px radius, 24 px padding. |
| P1-2 raw native actions | Fixed | Forms now use shared `.btn .btn-primary` / `.btn-secondary` (44 px on desktop and phone), inputs 44 px tokens-styled. Merge / Rename are a button plus input row. Form markup, class `rv`, names and POST targets are unchanged. |
| P1-3 type hierarchy | Fixed | Feature title in Instrument Serif 34 px (30 on phone), mono caps kind line, summary 15/1.5. The redundant `perf-coach` h2 is removed; h1 uses the shared page title (A3). |
| P1-4 "candidate" and leaked note | Fixed | The status shows as the shared badge "To review / Confirmed / Dismissed", top right of the panel, with the same label map in JS after a save. The `serve_site.py` note and the "156 features · 7 areas" line are gone from the main flow (the count moved into the sources disclosure). |
| P1-5 shortcuts hidden | Fixed | Mono line "C confirm · M merge · R rename · D dismiss · J/K next", hidden under 800 px and on `hover: none` devices. |
| P1-6 phone panel | Partly | Picking a row scrolls the panel into view on a narrow screen (smooth unless reduced motion). On phone the panel is now at y=740 (was 1,388) because the queue sits above the sidebar (A3). Sticky bottom action bar not done (would be a new widget). |
| P2-1 chip semantics | Fixed | `aria-pressed` kept in sync by JS, `role=group` on the row, separator between status and flag chips, 40 px (44 on phone), 14 px text. Chips stay anchors (no-JS fallback). |
| P2-2 counts strip | Fixed | Moved into a collapsed `<details>` "156 features · 7 areas · where they came from"; data and test strings kept. |
| P2-3 intro stack | Fixed | Lead and progress share a row; first row is at y=430 at 1440 (was 665). "Review queue" heading kept as an `sr-only` h3. |
| P2-4 disabled tile | Fixed | Opacity removed, `--muted` text on `--paper` (about 6:1), dashed border, copy "Not linked yet: Wiki, Diagram, ...". |
| P2-5 merge target | Partly | Visible label (button "Merge into" beside the field), placeholder "Pick a confirmed feature", `autocomplete=off`. Kept the input and datalist: changing to a select breaks test 170 and the data contract. See decision 1. |
| P2-6 hint tint / evidence | Partly | Hint uses the soft tint and border from the mock. Entry point / Files lines render only when the data exists (Code State has none). |
| P2-7 page weight | Partly | 156 articles and 604 forms kept (changing generation is structural). No-JS: `content-visibility:auto` on details to cut render cost. HTML size is 349 KB (was 311 KB; roughly +38 KB from the added classes and attributes). See decision 2. |
| P3-1 hard-coded colours | Fixed | Badge and hint use `--ok`, `--kind-bug`, `--muted` tokens. The old `CSS` string shrank to the logic rules only (hidden states, grid). |
| P3-2 landmarks | Fixed | Regions "Suggestions" and "Selected suggestion". `aria-current` on the row not added. |
| P3-3 progressbar name | Fixed | `aria-label="Features reviewed"`. |
| P3-4 toast | Partly | 8 px radius, 32 px Undo, safe-area bottom. Contents unchanged. |
| P3-5 arrow links | Partly | "Next area" is 32 px tall; sidebar box belongs to A3. |
| P3-6 footer stamp | Not done | Build sha is not available. Not invented. |

## Score estimate

Critique about 31 / 40 (was 24). Audit about 15 / 20 (was 12).

## Tests run

- `tests/test_170__feature_review_page.py`, `test_172__merge_hints.py`, `test_116__features_home.py`, `test_204__project_url_helper.py`: 29 passed.
- First run of 116 failed on my change to `class="rv"` (I had added a second class) and on the strip text; both fixed in markup, tests untouched.
- Full suite not run: `requests` is missing in this venv (an unrelated collection error in `test_109`).
- `pytest` was installed into the worktree venv to run the tests.
- Screenshots at 1440, 390 and 1440 no JS. Playwright could not launch here, so I did not measure computed sizes; touch sizes come from CSS values.

## Remaining

- Phone sticky action bar; `aria-current` on the selected row; 156-panel DOM weight; dark-theme check of badge tints (tokens are themed, not eyeballed).
- Not clicked: any action button (they POST).

## Needs a decision

1. Merge target as a `<select>` (the mock, and `lookout.js` already auto-submits on SELECT change). It needs `test_170` line 89 (`list="merge-targets-t"` datalist) changed. Recommend yes, with the confirmed list as options.
2. Page weight: render only the current area's detail panels (or lazy-load the others) instead of all 156. Changes generation and the no-JS anchors. Recommend a follow-up ticket.
3. Result-injection glue fix for Trace: not approved, not touched.
