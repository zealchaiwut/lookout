/commander-bulk-create

Project: zealchaiwut/lookout. Create ONE new sprint "Diagrams: option 6". Keep tickets S/M. Verify each on http://127.0.0.1:8765 with agent-browser, on perf-coach (Activity sync and reconcile, Training load, Week board). Design: docs/design/ui-v2/DiagramV6.dc.html (the mockup) and DiagramV6.png (how it must look) — add both, plus a short "Diagrams" section in SPEC.md. Match the PNG.

Decision (17 Dec): Map and Trace use Option 6: functions grouped inside their file box, drawn in tinted layer bands. Layout is deterministic code in diagram_render.py, no LLM drawing and no new dependency. The LLM only names groups and writes one-line descriptions, as today.

F1. Diagram model: layers, modules, relations
- Build one model per feature or trace from the code index:
  - layers in order (Screen · API · Backend · Database · Worker), each with its runtime name from targets.yaml;
  - modules = source files in the Backend layer, with their functions and the entry service of each module;
  - relations calls / writes / reads, with which function causes each one.
- Test: Activity sync and reconcile yields 2 API routes, 2 modules (reconcile.py with 8 functions plus reconcile_strava_to_workouts), the tables it writes, and the tables it reads.

F2. Shapes and layer bands
- One look per kind, as in DiagramV6.png:
  - screen: window with a dark top bar;
  - API: blue pill;
  - service: bold box with shadow; the entry service of a module sits at the top of its box;
  - function: small grey box with ƒ;
  - table: cylinder;
  - worker job: parallelogram.
- Each layer is a tinted band with an icon and a numbered title (1. API · Render blue, 2. Backend · Python green, 3. Database · Neon purple); write lines and tables use the database purple, calls are grey.
- A legend sits under every diagram.
- Test: every kind renders with its shape; the legend matches the kinds on screen.

F3. Grouped by file, few lines
- Functions are drawn inside their module box (two columns; more than 10 collapse to "+N more", click to expand).
- Lines run only between boxes in neighbouring bands:
  - API → module;
  - module → table, one line per table with a count label ("writes · 3 functions").
- Reads never get a line: they show as chips on the box that reads.
- A table already drawn for another entry point is drawn again as a dashed "same table ↑" copy instead of a long line.
- Tables are ordered by their first writer so lines stay straight.
- Test: the reconcile trace has at most 6 lines, none crossing a box or another line.

F4. Hover and click
- Hovering a function highlights the tables it writes, the counted line and its chips, and fades the rest.
- Clicking any box opens the side panel (kind, file and line, called by, calls, writes, reads, Open code on GitHub, Wiki).
- Works inside the pan and zoom viewer; keyboard focus does the same as hover.
- Test: hovering _sync_splits highlights only WorkoutSplit; clicking it opens its panel with the right file link.

F5. Use it on Map and Trace
- Map (per feature) and Trace (per entry point) both draw with this renderer inside the existing viewer, with the Trace call tree kept on the left and synced with the boxes.
- Remove the old column/bus router and the overview/detail split.
- Test: Training load, Week board and Activity sync render with no "1/2" groups and no bus lines; Fit shows the whole diagram at 1440 px.

F6. Outline view (no lines)
- An "Outline" toggle next to Fit shows the same model as stacked layer cards with items as chips and ↓ between layers (like the clean layer list): no lines at all.
- Outline is the default at phone width and the fallback with JavaScript off.
- Test: at 390 px the outline shows every API, module, function count and table with no horizontal scroll.

F7. Lint and crawler
- Extend the diagram geometry lint and scripts/uat_crawl.py:
  - no line crosses a box;
  - no two lines share a segment;
  - at most one line per (module, table) pair;
  - labels at least 12 px at default zoom;
  - every box has a link.
- Test: the 17 Dec Map output fails the lint and the new renderer passes on all perf-coach features.
