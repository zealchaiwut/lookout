# Features (B3): UX pass phase 2b

| View | Before | After |
|---|---|---|
| 1440, JS on | ![](before/features-1440.png) | ![](after/features-1440.png) |
| 390, JS on | ![](before/features-390.png) | ![](after/features-390.png) |
| 1440, no JS | ![](before/features-1440-nojs.png) | ![](after/features-1440-nojs.png) |

## Fixed
- P1-3 typography: feature title in Instrument Serif 34 px (28 px phone); status as a tinted pill.
- P1-4 raw "candidate" now reads "To review" (generator and the JS live update); the `serve_site.py` note is removed from the page.
- P1-5 shortcuts line (C, M, R, D, J/K) beside the filters, hidden on phone and coarse pointers.
- P1-6 phone: picking a row scrolls the panel into view (smooth, instant under reduced motion).
- P2-1 chips: wrapped in a labelled group (`aria-pressed` was already present).
- P2-2 source counts moved into a collapsed "Where these came from" under the list.
- P2-3 intro stack: removed the duplicate `perf-coach` h2 and the note; "Review queue" is now an h2. The queue starts at about y=400 (was 560).
- P2-4 disabled tile: full opacity, muted text, dashed border; copy "Not linked yet: wiki / diagram / ...".
- P2-5 merge target: placeholder "Confirmed feature" and a clearer aria-label.
- P2-6 hint box uses the soft tint and border.
- P3-1 hard-coded badge colours replaced by `--ok` and `--kind-bug`; P3-2 landmarks "Suggestions" and "Selected suggestion"; P3-3 progressbar named; P3-4 toast Undo is 36 px high.

## Already fixed by sprint 35
- P1-1 detail panel width and layout (about 580 px at 1440).
- P1-2 actions use shared `.btn` (40 px, 44 px on phone).

## Not fixed
- P2-5 select instead of the free-text field: the datalist stays, because test_170 expects it and a select changes the contract.
- P2-7 page weight: the page is now 335 KB (was 311 KB) with 156 panels. Fixing it means limiting the generated panels, which is structural. The no-JS page is still very tall.
- P3-5 and P3-6 (sidebar box link sizes, footer sha): shared shell code or missing data.

## Score estimate
Critique about 31/40 (was 24), audit about 15/20 (was 12).

## Tests
`pytest -k "feature or 116 or 157 or 164 or 170 or 172 or 197 or 207..212 or site_crawl"`: 182 passed, 2 skipped (run before the last CSS-only phone fix). Full suite not run.

## Remaining
Page weight (P2-7), merge select, no-JS height.

## Needs a decision
- Allow limiting the hidden detail panels (lazy stubs for all but the current area) to cut weight?
- Switch Merge into to a real select (changes JS and test_170 expectations)?
- Trace result-injection glue fix: not touched, only recorded.
