# Trace (B2): phase 2b fix

Files changed: `trace_view.py` (markup and copy only, no search/index/graph logic), `site/assets/lookout.css` (between `/* ux:trace */` markers). Not touched: `serve_site.py`, shared shell, `diagram_render.py`.

## Before / after

| View | Before (develop after sprint 35) | After |
|---|---|---|
| Index 1440 | ![](before/index-1440.png) | ![](after/index-1440.png) |
| Index 390 | ![](before/index-390.png) | ![](after/index-390.png) |
| Index 1440 no JS | ![](before/index-1440-nojs.png) | ![](after/index-1440-nojs.png) |
| Feature 1440 | ![](before/feature-1440.png) | ![](after/feature-1440.png) |
| Feature 390 | ![](before/feature-390.png) | ![](after/feature-390.png) |
| Feature 1440 no JS | ![](before/feature-1440-nojs.png) | ![](after/feature-1440-nojs.png) |

## Already fixed by sprint 35 (re-measured, left alone)
- P1-3 search field: labelled "Symptom", ink 1.5px border, radius 10, 48px, readable placeholder (only the submit button was still a grey default; fixed below).
- P1-2 side panel beside the diagram on desktop (flex row). I only narrowed the panel to 280-320px as in the mock.
- P1-1 diagram readable at natural size inside a scroll container (A4); toolbar line with node count, hint and "Text list" link; text list inside a closed `<details>` (P2-3 collapse, P2-4 toolbar).
- Index: duplicate "Features" list gone, tables list gone, intro copy matches the mock, h1 is "Trace" in the serif title.
- Focus ring on the search wrapper.

## Fixed in this package
- Submit button now `.btn .btn-primary` (ink), 48px.
- "All features" on the index is a row of `.chip` pills (still filterable by the existing JS, `li[hidden]` honoured); "Most traced" rows are 44px high, mono node count.
- Panel buttons use `.btn`: "Open code on GitHub" primary, "Wiki: <feature title>" secondary, full width, 44px, stacked (phone: neutralised the shared inline-link negative margin that made them overlap).
- Panel: filler rows removed (empty Related settings, 0 findings, 0 history, missing file/calls/writes); "Runs on" capitalised; History/Findings read "3 changes", "2 open"; kicker "Selected · service"; long file paths wrap (`minmax(0,1fr)`, `overflow-wrap`), no clip at 390.
- Text list: each section no longer repeats the start node in every path (the "From x" heading already names it); runtime shown as a small quiet mono label; summary has a 44px-ish hit area.
- Selected-node cue thicker (3px accent stroke), `:focus-visible` ring on diagram node links.
- Em dashes removed from page copy ("Trace" heading on the empty state and the back link "← Trace"; hint reworded: "Scroll sideways for the whole diagram. Click a box to see it in the panel.").
- Touch targets: Text list link, panel buttons, feature rows, chips, summary now at or near 44px. Reduced motion respected (no transitions added).

## Not fixed
- P3-1 footer stamp (`develop · 2026-08-19`, no sha), P3-2 global h1 style, P3-3 sidebar caption: shared shell, out of scope.
- Diagram node links remain small SVG targets (SVG is shared with Map/Diagrams, `diagram_render.py`); the diagram scrolls horizontally so boxes are at least readable. Large empty area in the diagram viewport at 1440 and 390 comes from the shared diagram natural width and fixed height; not changed here.
- Edge style (bus lines) and "Second entry point" label need `diagram_render.py` changes.
- Linked finding count and history links in the panel need data we do not have in the panel; rows are shown as plain text.
- `--text-muted` token note from phase 1 not touched.

## Needs a decision
- **P0-1 search results injected into the top bar.** `serve_site.py` `_trace_page` does `page.replace("</form>", "</form>" + results, 1)`, which matches the header `.shell-search` form, not `.trace-search`. With `?q=...` the "Best match" block and chips land in the header (header grows from 68px to about 200px); the empty state is injected the same way. Suggested fix: replace after the form with class `trace-search` instead (a one-line, no-contract change). NOT applied, per instruction. The no-JS answer to a search stays wrong until this is approved.

## Score estimate
Critique about 28/40 (was 20 on phase 1; sprint 35 got it to roughly 24). Audit about 15/20. Capped by the P0 glue bug and the shared diagram.

## Tests
`pytest -q tests -k "trace or 207 or 208 or 209 or 211 or 212 or site_crawl"`: 136 passed, 2 skipped (re-run after the final CSS tweak was not repeated; the last change was CSS only). No new failures.

## Remaining
Approve the P0 server fix; shared items (footer sha, h1, diagram node target size and viewport height).
