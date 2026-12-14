# Shared A4: diagram sizing

## Re-measure on current develop (after sprint 35)
- Trace (`.trace-diagram`): already fixed by sprint 35. SVG renders at 1.00 (1306x394, 1992x668) inside an `overflow-x:auto` figure; node links are 220x48; a "Scroll sideways" hint exists. Kept as is.
- Map (`.mp-diagram`): already 1.00 scale, `overflow-x:auto`, boxes 176x49 or larger, at 390 and 1440. Kept; only added the scroll cue and bumped `.mp-kind` from 10px to 11px.
- Diagrams feature pages (`diagrams/feature-*.html`): still broken. SVG is `width:100%;height:auto`, so at 390 it scaled to 0.20 to 0.31 (13px text became 3 to 4px), no scroll container.
- Diagrams index thumbnails (`.dx-thumb`): decorative (aria-hidden, text stripped, link to the full page), 90px high. Left unchanged; legibility is provided by the full page.

## Changed
- `site/assets/lookout.css`, block `/* ux:diagrams */`:
  - `.dx-view, .trace-diagram, .mp-diagram`: `overflow-x:auto`, `max-width:100%`, `overscroll-behavior-x:contain`, plus a scroll cue made of edge shadows (local/scroll background gradient technique, no JS, shows only when content overflows).
  - `.dx-view > svg[role="img"]`: `width: var(--dw)`, `max-width:none`, so the diagram keeps its natural size and scrolls.
  - focus ring on the three scroll containers, `.mp-kind` 11px.
- `diagrams_index.py` (`_scroll_figure`, used for feature pages only): wraps each diagram in `<figure class="dx-view" tabindex="0" role="group" aria-label=...>` with `--dw` taken from the viewBox width. Markup only, no change to `diagram_render.py`, `trace_view.py`, `serve_site.py`.
- `ux-pass/lookout/measure_a4.py`: measuring helper (scale, scroll, link target size).

## Verified
- `measure_a4.py` at 390 and 1440 on trace (race-finish-estimate, plan-matching), diagrams feature pages, map pages: all diagrams at scale 1.00 (nodes 13px text); at 390 each sits in a scrolling container (`scroll`), at 1440 they fit or scroll when wider than the column. Link targets at least 176x49 (trace 220x48).
- Screenshots reviewed at 390 (trace, diagrams feature, plan-matching) with edge-shadow cue visible.
- CSS and wrapper are JS-independent, so no-JS rendering is the same (the Trace hint was already static HTML).
- Tests: `pytest -k "diagram or trace or map or site_crawl or test_207..212"`: 236 passed, 2 skipped.

## Remains
- Diagram wide screen cap: Trace plan-matching is 1992px wide and needs scrolling even at 1440 (inherent to its column layout; reducing it would need `diagram_render.py` changes, not done).
- Link targets in Trace are 48px tall but nodes inside Diagrams feature pages are not links (none exist there).
- Trace result-injection glue fix: not approved, only recorded.
