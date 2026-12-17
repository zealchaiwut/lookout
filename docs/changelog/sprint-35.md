# sprint-35 changelog

- #208: Wiki list in the sidebar. Features without a page show "Not written yet" with a "Write it" button; a Suggested topics list is added. `POST /wiki/<project>/<feature>/write` (localhost only, confirmed features only) calls `resync.write_wiki`, which runs only the wiki stages (sections, then narrative when an LLM is enabled) and regenerates the site. Returns JSON when `Accept: application/json`, else a 303 redirect. 404 for unknown targets or unconfirmed features; 422 when no feature graph or local checkout exists. `wiki_page.py` layout adjusted to match.
- #209: Fixed the Findings page script error (`doc` undefined in `lookout.js`), table widths, and stacked cards below 900 px.
- #210: Trace page is symptom-first, with a per-feature page, a more readable diagram (`diagram_render.py`) and a collapsed text list (`trace_view.py`).
- #211: Full-width layout and a phone layout (`render_site.py`, `lookout.js`). The Resync panel gets a backdrop, title, close button and focus trap. `scripts/uat_crawl.py` updated for the new layout.
- #212: Project home (`project_home.py`, `gather.py`): last change comes from the newest commit, no Situation link, Recent changes and Data sources sit in the right column.
- Tests: `test_208__wiki_sidebar.py`, `test_209__lookout_js_scope.py`, `test_210__trace_page.py`, `test_211__full_width_layout.py`, `test_212__project_home.py`. `lookout.js` now allows a third `fetch(` for Write it.
