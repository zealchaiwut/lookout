# lookout UX pass: page inventory

## Usage

- Serve: `PORT=9150 ux-pass/lookout/start.sh` (renders `site/` from the local `vault/` with `render_site.py`, then runs `serve_site.py` in the foreground on 127.0.0.1:$PORT, default 9150). Uses `.venv/bin/python` (3.12). Stop it by pid.
- Rebuild without restarting: `.venv/bin/python render_site.py` (serve_site reads `site/` per request). `site/` is git-ignored.
- Screenshot: `.venv/bin/python ux-pass/lookout/shot.py URL_PATH OUT_PNG WIDTH [--base URL] [--nojs]`
  e.g. `.venv/bin/python ux-pass/lookout/shot.py /perf-coach/index.html out.png 390` (WIDTH 1440 or 390; full page; `--nojs` disables JavaScript). Verified against the test server (png written at 390 and 1440). Uses the headless-shell Chromium at the ms-playwright cache path.
- URL paths per page: `ux-pass/lookout/pages.json`. Reference project is perf-coach (the boards are perf-coach); also asset-studio, commander, crux, viral-radar.
- Verified: all 9 paths return HTTP 200 on the served app.

## Inventory

Common to all: shell/top bar/footer/search/resync panel in `render_site.py` (`render_shell_header` ~L1439, `render_shell_footer`, `_resync_forms` ~L1402, shell CSS inline ~L1575+); styles `site/assets/lookout.css` (+ generated `site/style.css`); behaviour `site/assets/lookout.js`. Local server and POST endpoints: `serve_site.py`.

| Page | Generated file (route) | Source | Board | Reach |
|---|---|---|---|---|
| overview | `site/<project>/index.html` | `project_home.py`, `render_site.py` (home facts ~L1836+), `todo_view.py`, `project_flow.py`, `project_changelog.py` | Main.dc.html | `/perf-coach/index.html` |
| features | `site/<project>/features/index.html` | `features_page.py`, `features_index.py`, `catalog_review.py`, `feature_catalog.py`, `render_site.py` | Features.dc.html | `/perf-coach/features/index.html` |
| screens | `site/<project>/screens/index.html` | `screens_page.py`, `screen_diagrams.py`, `capture.py` | Screens.dc.html (+ Shot.dc.html frame) | `/perf-coach/screens/index.html` |
| wiki | `site/<project>/wiki/index.html`, `wiki/<feature>.html` | `wiki_page.py`, `wiki_sections.py`, `wiki_narrative.py`, `wiki_drift.py` | Wiki.dc.html | `/perf-coach/wiki/race-finish-estimate.html` |
| diagrams | `site/<project>/diagrams/index.html`, `diagrams/feature-*.html` | `diagrams_index.py`, `diagram_render.py`, `system_diagram.py`, `screen_diagrams.py`, `render_site.py` (`write_diagrams`) | Diagrams.dc.html | `/perf-coach/diagrams/index.html` |
| map | `site/<project>/map/index.html`, `map/<feature>.html` | `map_view.py`, `map_layout.py`, `atlas_map.py` | Map.dc.html | `/perf-coach/map/race-finish-estimate.html` |
| trace | `site/<project>/trace/index.html`, `trace/<feature>.html` | `trace_view.py`, `trace_graph.py`, `atlas_trace.py` | Trace.dc.html | `/perf-coach/trace/index.html` |
| findings | `site/<project>/findings/index.html` | `findings.py`, `todo_view_assessment.py`, `render_site.py`; POST `/findings/…` in `serve_site.py` | Findings.dc.html | `/perf-coach/findings/index.html` |
| resync | slide-over `#resync-panel` in every page's header; no-JS page `site/resync.html` | `render_site.py` (`_resync_forms`, `render_resync_page_body`), `resync.py`, `serve_site.py` (POST `/resync`, `/resync/<project>`), `site/assets/lookout.js` (`[data-resync-toggle]`) | Resync.dc.html | open any project page and click Resync in the top bar; fallback `/resync.html` |

## Notes

- Do not click Start resync during the pass: it POSTs to `/resync` and runs `bin/lookout` and a re-render (and optional capture/LLM), which changes the vault.
- Existing `scripts/uat_shots.py` is selenium/file:// based and was not used.
- `.venv` was prepared by the orchestrator; nothing was installed. PRODUCT.md and DESIGN.md were read and left unchanged.
