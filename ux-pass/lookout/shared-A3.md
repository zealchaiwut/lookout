# Shared package A3: shell and layout

## Re-measured first (current develop, before edits)
Already fixed by sprint 35 / A1 / A2, left alone: header nav on one scrolling row at 390, search placeholder not truncated, project switcher summary 44px, Resync panel, Findings and Wiki titles already Instrument Serif (Findings had two `h1`).
Still open and fixed below: Geist 25.6px `h1` on 6 pages, mono crumb on every page, Map without `h1`, Findings two `h1`, 72ch cap on all page roots, sidebar above content on phone (h1 at y=268 to 612 without JS), duplicated sidebar brand, footer `—` placeholders, `code` in em.

## What changed
- `render_site.py` (CSS and `_page`)
  - `h1, .page-title`: Instrument Serif 400, 44px (34px under 720px); `.page-title--sm` 36px (30px phone), used on the `/resync.html` h1. Global bold 1.6rem `h1` rule replaced.
  - 72ch rule now excludes `.fp, .wiki-layout, .sc-grid, .dx-grid, [class^="ph-"], .trace-feature`. Prose paragraphs, lists and headings stay capped.
  - `code` font-size 13px (was .875em).
  - Phone (max-width 720px): `.layout` stays `display:block` (test_ac15) then becomes a flex column; `.sidebar` is `order:2`, so with JS off it sits after the content, with a top border. With JS the existing drawer is unchanged. Content padding top .75rem. Sidebar summaries, tree links, leaf links, `.ft-badge` and pending links get 44px min height. Project switcher list links 44px at all widths.
  - `_page`: the mono crumb is omitted when empty and all callers pass `""` (kept only for vault notes, test_breadcrumb_shows_the_vault_path); the sidebar `<aside>`, Features toggle and backdrop are omitted when there is no sidebar content; the sidebar `.brand` link and its CSS are removed.
  - Review box (`.ft-pending`) is a solid `--rule-solid` box on `--paper-2` instead of dashed; its link is 44px high.
  - `render_shell_footer`: lists only the fields that exist (branch, sha, date). No sha means no sha field, nothing invented. Empty stamp gives an empty footer.
  - Resync and "go to" pages: `h1` gets `.page-title` classes.
- `map_view.py`: feature title `h2` is now `h1.mp-title` (one `h1`). `lookout.css` `.mp-head .mp-title` replaces `.mp-head h2`.
- `wiki_page.py`: `.wiki-title` no longer overrides the size.
- `findings.py`: the embedded trace findings notes (inside `<details>`) have their `h1` demoted to `h2`; the page has one `h1`.
- `tests/test_106__shared_page_shell.py`: stamp without sha is now `trunk · 2026-04-01` (the old `—` placeholder is intentionally gone).
- `site/assets/lookout.css`: seeded marker blocks at the end for findings, trace, features, screens, wiki, map, overview, diagrams, resync, write, each as `/* ux:<slug> */` and `/* /ux:<slug> */`, separated by a blank line, `/* --- */`, blank line.
- Added `ux-pass/lookout/shared-A3-measure.py` and `shared-A3-kids.py` (read-only measurement scripts).

## Verified
- All nine pages (plus `/resync.html`) at 1440 and 390, JS on, and 390 with JS off, via `shared-A3-measure.py`: one `h1` on every page, Instrument Serif 44px (34 phone, 36 and 30 on Resync), no crumb, no sidebar brand, no horizontal overflow (`scrollWidth` equals viewport), search placeholder not clipped, footer `develop · 2026-08-19`. Phone h1 now at y=181 to 263 (was 268 to 612), y=709 on Map without JS.
- Screenshots viewed: Features at 1440 and Overview at 390 without JS (content first, sidebar below, readable).
- Tests: `-k "wiki or 106 or 162 or 163 or 173 or 176 or 178 or 181 or 187 or 207..212 or features or findings or screens or trace or map or diagram or site_crawl or static_site or resync"`: 444 passed. Remaining failures are only the known ones (test_126 tunable_values, static_site_88 ac8 x2, ac10).

## Remains
- 4 to 7 sub-44px targets remain at 390 with JS (inline wiki and sidebar items); per-page packages should check them.
- Map h1 appears at y=763 on phone because the picker lists stack above the feature (B6).
- Phone header is still three rows (brand, switcher, Resync / search / nav, 169px); nav is one scrolling row. Not reduced further.
- Dark mode not checked. Per-page title tweaks (Wiki 48px in the board) are left to the page packages.
- Trace result-injection glue bug: recorded only, not touched.
