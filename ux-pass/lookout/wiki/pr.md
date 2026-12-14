# Feature wiki (B5): fixes on develop after sprint 35

Page: `/perf-coach/wiki/race-finish-estimate.html`. Files changed: `wiki_page.py` (markup and copy), `site/assets/lookout.css` (between `/* ux:wiki */` markers). No shared shell code touched.

| View | Before | After |
|---|---|---|
| 1440, JS on | ![](before/wiki-1440.png) | ![](after/wiki-1440.png) |
| 390, JS on | ![](before/wiki-390.png) | ![](after/wiki-390.png) |
| 1440, no JS | ![](before/wiki-1440-nojs.png) | ![](after/wiki-1440-nojs.png) |

Page height at 1440: 7017 to 7731 px (targets now 44 px tall, columns folded); at 390: 12132 to 12411 px.

## Fixed in this package

- **Nested `<main>` (issue 5):** `.wiki-main` is now a `div`; the document has one `<main>`.
- **Targets 44 px (issue 6):** step code links, Map / Diagram / Trace, "Open the finding", settings "Where" links, rail links and the answer control are all at least 44 px (measured: 0 under 44 at 1440 and 390; before 46 of 65 under 24). "Answer and record decision" is now the dark button of the mock.
- **Phone overflow and cut-off code links (issue 3):** the page no longer scrolls sideways at 390 (`scrollWidth` 390; before 4 elements past the edge). Step meta wraps anywhere; the settings table becomes stacked cards on phones, and Name no longer breaks mid-word on desktop (`nowrap`).
- **Step numbers (issue 4):** use `--font-title` (the undefined `--serif` was the cause), muted, accent only on the flagged step.
- **Verified cards quieter, flagged step stands out (issue 8):** white surface, "Verified" is plain muted text instead of 17 green pills; the flagged card keeps its 1.5 px accent border on a tint, and a count sits in the section lead ("1 of 18 steps disagree with the docs").
- **API section (issue 9):** column lists longer than 8 fold into "N more columns" in a `details` (names stay in the DOM, no JS needed); `h3` spacing added.
- **Empty states (issue 10):** screen, history, open questions and known issues now say why and what to do.
- **Step-number aria-label (issue 16):** `aria-label="Step N"`.
- **Settings copy (issue 15):** "Step 13: title" and "Defined in file" replace the templated sentences.
- **Hard-coded colours (issue 12):** the new rules use tokens (`--accent`, `--kind-bug*`, `--paper-2`, `--ink`). The old hard-coded values in `wiki_page.CSS` are overridden, not deleted.
- **Focus:** visible `:focus-visible` outline on wiki links, summaries and rail.

## Already fixed by sprint 35 (verified on current code)

- Two-column layout and title position (issue 1): the title starts at y about 108 at 1440.
- Display face on the title (issue 4, first half): Instrument Serif.
- One list instead of two navs (issue 2): the sibling list is now in the sidebar; the page rail only has the 6 anchors.
- Blue links (issue 7).
- Content is identical without JS.

## Not fixed

- Footer stamp `develop · 2026-08-19` and the sidebar width (issue 11): shared shell, out of scope.
- Em dashes in generated API text (issue 13): they come from vault markdown (`file — path:line`) rendered by `render_md`; changing them is a data or generator change.
- Type scale of 15 sizes and Geist weights 500/700 (issues 14, 17): need shared `code` size and the font link in `render_site.py`.
- Back-to-top / sticky anchors (issue 18): the rail is now short enough to sit in view; no new widget added.
- History rows with replaces chips could not be checked: this page has no history data.

## Score estimate

Critique 24/40 to about 30/40. Audit 11/20 to about 15/20.

## Tests

`pytest -k "wiki or 182 or 129 or 207 to 212 or site_crawl"`: 96 passed, 2 failed, both on the known list (`test_126__tunable_values_match_source`, `test_static_site__88::test_ac10_live_vault_has_no_unresolved_wikilinks`). No new failures. After the last copy tweak, `-k "wiki or 182 or 129"` was rerun: same 2 known failures.

## Remaining items

- Add Verified / disagree counts to the rail entry for How it is calculated.
- Collapse the 18 formulas behind one toggle if the page is still long.

## Needs a decision

- Shared: footer stamp sha, sidebar on the wiki page (the board has none), Geist 500/700 weights.
- Trace result-injection glue fix is recorded only, not applied (not approved).
- Helper files `measure.py`, `edit.py`, `ins.py`, `css.txt` in this folder are scratch; delete before committing.

## Review round 1 fixes

- **Phone answer form (defect 1):** `.q-answer form.rv` is now a stacked column. The textarea and Supersedes input are full width and at least 44 px tall, and the "Record decision" button is 44 px and fully on screen. Measured at 390: right edge of every form element 353 (limit 390), input 44 px, button 44 px.
- **Folded columns (defect 2):** `_fold_columns` in `wiki_page.py` now joins the `<code>` chips with a space so they wrap, and `.cols-more code` has `overflow-wrap: anywhere`. Measured with all `details` open: max right edge 1392 at 1440 and 368 at 390.
- Screenshots in `after/` refreshed. Tests: 96 passed, same 2 known failures.
