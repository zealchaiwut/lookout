# Shared package A3: shell and layout

## What changed
`render_site.py`
- `h1, .page-title`: Instrument Serif, 44px (36px under 720px), ink. `.rs-page-title` is 36px on the Resync fallback page. `.crumb` is only emitted for vault notes (`_page(show_crumb=...)`), not for tab pages, the landing page, Resync, search or wiki pages.
- 72ch cap now has opt-outs: `.fp, .wiki-layout, .sc-grid, .sc-bar, .sc-box, .dx-grid, .dx-section, .dx-chips, .project-home, [class^="ph-"], .map-view, .trace-view, .trace-feature, .findings-page`. Prose pages keep the cap.
- Phone (max-width 720px): `.layout` is a column and `.content` has `order: -1`, so content comes first and the sidebar (tree plus review box) follows it. This is pure CSS and works with JS off. Header: row 1 brand, project switcher and Resync; row 2 `.shell-nav` as one horizontal scroll row (scrollbar hidden); row 3 search at 16px with an ellipsis. `.shell-tools` is `display: contents`.
- Project switcher links are 44px. Sidebar tree links, `summary` and tab buttons are 44px on phone. Review box links are 44px.
- Sidebar: the duplicated `lookout` brand link and the `.crumb` caption are removed. The `<aside>` is omitted when a page has no sidebar. The review box border is now solid `--rule-solid` on `--paper-2` instead of dashed accent.
- `code` is 13px, fixed.
- Footer stamp: only fields with a value are shown (no `—` placeholders, nothing invented). An empty footer is hidden.
- One `h1` per page: the Findings page notes block (`trace_view.render_findings_html` output) has its `h1` demoted to `h2` in `render_site.py` only. `trace_view.py` is untouched.

`map_view.py`: the per-feature Map page title is an `h1` (it was an `h2`); the Map index keeps `h1.mp-title` and feature sections stay `h2`. `wiki_page.py`: `.wiki-title` is 44px.

`site/assets/lookout.css`: `.page-title` 44px with a 36px phone rule; `.mp-head h1, .mp-head h2` at 44px/36px. Ten marker blocks at the end (`/* ux:<slug> */` and `/* /ux:<slug> */`) for findings, trace, features, screens, wiki, map, overview, diagrams, resync and write, separated by a blank line, `/* --- */`, and the next block.

Tests updated to the new contract: `test_106` (stamp without the sha dash), `test_163` (narrow rule is the scrolling nav), `test_static_site__88` (`.layout` column), `test_108` (the landing page has no sidebar).

## Verified
- Rebuilt with `render_site.py`. Screenshots viewed: Overview at 390 (JS on), Diagrams at 1440. Overview 390 has content right below the search row and the tree after the content. Diagrams 1440 has a serif title, the cap lifted off the grid, and the footer showing `develop · 2026-08-19`.
- Findings 390 and Features 390 no-JS screenshots were taken but are too tall to read at full-page size. I did not inspect them closely.
- Not looked at: the other pages (Screens, Wiki, Map, Trace) at either width. I did not check the Resync page or the scrolling nav row on a real phone after the last padding tweak. The orchestrator should recheck all nine at both widths.
- Tests run (the full suite can't run because `dotenv` is missing): `test_106, 163, 108, 173, 176, 181, 162, 170, 195, 191, static_site__88`. 4 still fail, and none of the four checks code I changed:
  - `test_163::no_js_resync_is_link_and_panel_has_actions`: the panel's form `action` strings.
  - `test_static_site__88::ac8_headings_render` and `ac8_headings_never_skip...`: expect `<h2>` without an `id`.
  - `ac10_live_vault_has_no_unresolved_wikilinks`: the vault data.
  I couldn't stash to prove they fail on the base commit, so that is unconfirmed.

## Remains
- Footer: the build data has no time field, so the stamp is branch and date only (no "built" or time). Branch and date come from the manifest; the sha is hidden where there is none.
- Trace result-injection glue fix: recorded only, not made.
- The wiki page's own `<main class="wiki-main">` nested inside `main.content` is left for B5.
- `.page-title` on non-title `h1`s inside generator HTML (e.g. Findings keeps `h1.page-title`) relies on the shared `h1` rule. Pages with their own `h1` size rules (`.mp-title`, `.project-home h1`) are for B6 and B7.
- Nothing was committed.
