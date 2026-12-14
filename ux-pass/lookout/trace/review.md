VERDICT: PASS

# Trace (B2) review, round 1

Reviewer re-measured both pages (`/perf-coach/trace/index.html`, `/perf-coach/trace/activity-sync-and-reconcile.html`) at base http://127.0.0.1:9161. Shots: `shots/rv-feat-1440.png`, `rv-feat-390.png`, `rv-feat-1440-nojs.png`, `rv-idx-1440.png`, `rv-idx-390-nojs.png`. Tab script: `rv_tab.py`.

Environment note: `.venv` had no pytest, requests, pyyaml or python-dotenv. I installed them with pip into the worktree `.venv` (untracked, no repo files changed) to run the tests.

## Tests
- `pytest -q tests/test_134* tests/test_177* tests/test_178* tests/test_179* tests/test_188*`: 38 passed.
- A wider `-k "trace or render_site or diagram or shell"` run stopped at a collection error in `tests/test_feature_graph_json_schema_docs_fixtures__102.py`. I did not investigate it. It is not a file B2 touches, but I did not confirm it also fails on main.
- pr.md says tests were not run. That is now covered.

## P0/P1 from report.md
| Issue | Result |
|---|---|
| P0-1 results land in top bar | Not fixed, reason recorded (glue fix not approved). Confirmed still present: with `?q=duplicate+activity+after+sync` the header grows to 216 px. Acceptable under the brief. |
| P1-1 diagram unreadable | Fixed. `.trace-scroll` has `overflow-x:auto`, svg is 2984x808 at scale 1.0, minimum text 10 px (was 0.9 to 2 px). Region has `tabindex=0`, `role=region` and an aria-label. |
| P1-2 panel beside diagram | Fixed. At 1440 the panel is 280 px wide at x=1120, beside the diagram. At 390 it is 358 px wide and stacks below. |
| P1-3 input and button | Fixed. 48 px bordered field with a visible "Symptom" label and a 16 px font. Button is the primary ink style. Label count is 1. |
| P1-4 index list | Fixed. Duplicate list gone, 6 feature chips, tables collapsed in a "Tables (22)" details. The no-JS index renders all of it (`rv-idx-390-nojs.png`). |
| P1-5 touch targets | Mostly fixed, reason recorded. See D3 below. |

Scroll: no page-level horizontal overflow at 390 (`sw=cw=390`). The only wide elements are the svg inside its scroll region and the shell nav, which was already scrollable.

## Defects
- **D1 (P2, claim false): focus and selected stroke are not 3 px.** pr.md P1-1/P2-5 say selected and focused nodes get a 3 px accent stroke. `diagram_render.py:465` writes the stroke inline on each `rect` (`style="…stroke-width:1;"`), and the CSS rules at `lookout.css:321-322` (`.node-link:focus-visible .node rect`, `.node.sel rect`) have no `!important`, so inline wins. Measured while tabbing: focused `a.node-link` rect `stroke-width` is 1px; the focal node is 2px (inline). Keyboard focus is still visible, because the global `a:focus-visible` gives a 2px outline (tab stops 22 to 33 show `solid 2px`), so this is not a blocker. Fix: use `!important` in the page-scoped rule, or correct the pr.md claim.
- **D2 (P2): the diagram card opens mostly empty.** `.trace-diagram` is about 900 px tall at 1440 and about 700 px at 390 (the svg is 808 px high). At 1440 only 2 API nodes and a clipped `reconcile_workouts` are in view, and the rest of the card is blank. At 390 about 150 px of whitespace sits above the first node. The text is readable, but the first view does not show the flow. The 2984 px width was acknowledged as a `diagram_render.py` limit in pr.md.
- **D3 (P2): small targets remain.** Panel "Calls", "Called by" and "Writes" inline links measure 18 px high (146x18, 85x18, and similar, about 12 of them). Node links are full size. Shell items are shared: the sidebar `summary` is 20 px high, the shell brand 34 to 40 px, and the sidebar tab buttons 36 px. pr.md claims "page-level links at 44 px", which holds for chips, buttons, table links and the back link but not for the inline panel links.
- **D4 (P3): the text list is collapsed by default.** It needs one click without JS (native `<details>`). The paths are not visible by default, and pr.md records this. Grouping by shared path prefix was not done (recorded).
- **D5 (P3): the search input is 23 px high.** The 48 px bordered wrapper is the visible target and a label wraps it, so this is fine in practice. It was flagged by the detector-style measure.
- **D6 (P3): em dashes.** Two lines in the feature html still contain `—`. pr.md says the `<title>` ("Trace — x") comes from `render_site.py` and is shared.
- **D7 (P3): the "Runs on" value shows lowercase `render`.** It is raw data, recorded.

## Detector
`detect.mjs --json` on both files returns only `overused-font` (Geist) and `single-font` ("geist mono"). Both are false positives, because the fonts are mandated by the SPEC and the page loads Instrument Serif, Geist and Geist Mono. No side-stripe, gradient text, glass or other findings.

## Contrast
Using the report's token values: link #2e5aa8 on paper 6.13, muted #4f5d75 on paper 6.11, accent #bf4520 on paper 4.71, ink 11.82. All pass 4.5. Links are now `rgb(46,90,168)`, matching the mock's link blue. The `--soft` colour was not used for text on these pages.

## Tab order
The order is sensible: shell, then sidebar, then back link, "Open as text list", the diagram scroll region (focusable, labelled), 16 node links, and then the panel. Every stop shows a visible 2 px outline. The search input draws its focus ring on the `.trace-field:focus-within` wrapper (`lookout.css`, `/* ux:trace */` block).

## No-JS
Both pages keep their content. Index: search form, chips and the Tables details. Feature: title, toolbar, diagram with 16 links, focal panel, Tables, and the Text list details. The panel shows the focal node only; panel swapping needs JS, as before. Not a regression.

## Phone
At 390 there is no clipped File path (it now wraps, `rv-feat-390.png`). The panel stacks under the diagram, the "Wiki: Activity sync and reconcile" button is 316x44, and the toolbar shows "Scroll sideways to see the whole diagram".

## Regressions
None found. The `test_178` change (Findings and History rows hidden when empty) is consistent with SPEC and with the mock hiding empty rows.

## Scores
- Critique: 31/40 (was 20). Visibility 3, match with the real world 3, user control 3, consistency 4, error prevention 3, recognition 3, flexibility 3, minimal design 3, error recovery 2 (P0 glue bug), help 4.
- Audit: 16/20 (was 11). Accessibility 3, performance 3, responsive 3, theming 4, anti-patterns 3.

pr.md's own estimates (about 31 and about 16) are fair.
