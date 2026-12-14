# B8 Diagram index: fix report

Page `/perf-coach/diagrams/index.html`. Board: `docs/design/ui-v2/Diagrams.dc.html`. Not committed.

## Before / after

| View | Before | After |
|---|---|---|
| 1440, JS on | ![](before/diagrams-1440.png) | ![](after/diagrams-1440.png) |
| 390, JS on | ![](before/diagrams-390.png) | ![](after/diagrams-390.png) |
| 1440, no JS | ![](before/diagrams-1440-nojs.png) | ![](after/diagrams-1440-nojs.png) |

(`before/diagrams-390-nojs.png` also exists; no after was requested.)

## Issue by issue

| Issue | Status | What changed |
|---|---|---|
| P1-2 Card surface | Fixed | `.dx-card` uses `--paper-2`, `--rule` border, `--rule-soft` band divider; band is `--paper`. |
| P1-3 Title | Fixed | `<h1 class="page-title">` (Instrument Serif 44 px). Lead is now the mock sentence, with "; each box in a diagram links to its code." |
| P1-4 Reason copy and grammar | Fixed | Reasons start "Not built yet:", subject-verb agreement ("training-log.js, training.js make"), and end with "Check the run log, then build it." No data invented. The resolved-cause wording is unchanged. |
| P1-5 Missing cards | Fixed | Reason and Build button are inside the accent-tint band; title below. Dashed 1 px accent border as in the mock. |
| P2-1 Filter chips | Fixed | Now `.filter-chip` / `--active` (40 px) with `aria-pressed`, kept in sync by `lookout.js`. |
| P2-2 Build button | Fixed | `.btn` 40 px, accent outline and text. It is disabled without the server, with a `title` saying it needs `serve_site.py`. |
| P2-3 Grid columns | Fixed | Screen grid minmax 340 px (3 columns at 1440), system and feature grid 240 px (4 columns), 16 px gap. Collapses to one column on the phone. |
| P2-5 Chip counts | Fixed | Shows "built of total" when something is missing: All · 5 of 9, System · 0 of 1, Screens · 0 of 3, Features · 5. System is counted from the real card instead of a hard-coded 1. |
| P2-6 Focus ring | Fixed for this page | Accent 2 px ring on cards, Build and chips. |
| P3-1 Kind label on screen cards | Fixed | Hidden on Screen cards, kept for System and Feature. |
| P3-3 System card border | Fixed | 1.5 px ink border (dashed accent when missing). |
| P3-4 Hardcoded colours | Fixed | Fallbacks and `--bg/--text/--border` aliases replaced with `--ink/--paper-2/--rule/--accent`. |
| P1-1 Phone content below the fold | Already done by A3 | The sidebar now sits below the content. No change here. |
| P2-4 "Training Log" heading | Not fixed | Heading comes from the file name; "Training screen" would need new naming logic. |
| P3-2 Thumbnail content | Not fixed | Thumbnails are real diagrams with text stripped. Redrawing them is a new widget. |
| P3-5 Footer sha | Not fixed | Build data gap, shared, not invented. |
| Mock extras | Not done | The "Opening a diagram that doesn't exist" panel, the "see why in run log" link and the placeholder note have no data or route behind them. |

Shared files touched: `site/assets/lookout.js` (the chip handler now also sets `aria-pressed` and `filter-chip--active`; the page-specific block). No shell code was changed.

## Score estimate

Critique about 31/40 (was 24). Audit about 17/20 (was 13).

## Tests

`.venv/bin/python -m pytest -q tests/test_173__diagrams_index.py tests/test_174__missing_diagram.py tests/test_214__diagram_thumbnails.py tests/test_162__design_tokens_components.py tests/test_106__shared_page_shell.py` gives 26 passed.
Updated expectations: test_173 (h1 class, chip labels "All · 5 of 6", "Screens · 2 of 3"), test_174 (dashed border is now 1 px).
Running `-k` across all of `tests` fails at collection on 10 unrelated files, which I did not investigate. I installed pytest into `.venv`, which did not have it.

## Remaining items

- Chip counts read "0 of N" for Screens and System. That is accurate for this vault, but it may look alarming.
- Filtering announces no result count to screen readers.
- The Trace result-injection glue fix is not part of this page and was not touched.

## Needs a decision

1. Should the screen section heading be "Training screen" (mock) instead of the file-derived "Training Log"? It needs a naming rule in `diagrams_index.py`.
2. Should the "see why in run log" link and the "Opening a diagram that doesn't exist" panel be added? They need a run-log URL that exists.
3. Is "built of total" the intended chip count format? The tests now assert it.
