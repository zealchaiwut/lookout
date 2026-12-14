# B1 Findings triage: fixes

Page: `/perf-coach/findings/index.html`. Mock: `docs/design/ui-v2/Findings.dc.html`. Commands applied: harden, adapt, clarify, distill, normalize.
Files: `findings.py`, `render_site.py` (one call argument), `site/assets/lookout.js` (findings block), `site/assets/lookout.css` (between `/* ux:findings */` markers). No change to serve_site.py, trace_view.py, API or vault data.

## Before / after

| View | Before | After |
|---|---|---|
| 1440, JS on | ![](before/desktop-1440.png) | ![](after/desktop-1440.png) |
| 390, JS on | ![](before/phone-390.png) | ![](after/phone-390.png) |
| 1440, no JS | ![](before/nojs-1440.png) | ![](after/nojs-1440.png) |
| 390, no JS | ![](before/nojs-390.png) | ![](after/nojs-390.png) |

Page height: 16,017 px to 5,315 px (1440); 25,910 px to 11,149 px (390).

## Issue by issue

| Issue | Status | What changed |
|---|---|---|
| P0-1 JS crash (`doc is not defined`) | Fixed | `document.createElement`, sink iframe created once, handlers wired for every row. Verified in browser: no page errors, 38 of 39 rows collapsed on load, first row open, `apply()` runs. |
| P0-2 Actions unreachable, text overlap | Fixed | `.findings-page` gets 1200px max width (was the 72ch cap, via the existing exemption in the shell rule), columns `150 / 1fr / 190 / 90 / 220`, `min-width` removed. Confirm and Dismiss end at x=1379 of 1440. No overlap. |
| P1-1 Phone 900px strip | Fixed | Under 900px each row is a card: kind, title, detail, feature and date, then full-width Confirm and Dismiss. No horizontal overflow at 390. |
| P1-2 Expand not keyboard reachable | Fixed | Title is a real `<button aria-expanded aria-controls>` with a caret, visible focus ring. Enter toggles (checked). |
| P1-3 Chip state | Fixed | `aria-pressed` kept in sync, two labelled `role="group"`s, separator `aria-hidden`. The chip row is hidden without JS (no dead controls). |
| P1-4 Leaked "new" badge | Fixed | Badge only for Confirmed or Dismissed, hidden otherwise. |
| P1-5 Detail hidden | Fixed | First row open, others open on demand. All open without JS. Panel has the mock heading "Biggest changes since the doc was edited". |
| P2-2 Kind badge | Fixed | 999px pill, 13px/500, Geist (`--font-node`). The override sits in the findings block, so it only affects `.kind` on this page. `.kind` is also emitted by `render_site.py`, `wiki_page.py` and `features_page.py`; those pages still have the old 6px tag (the mock pill could be promoted to the shared rule, not done here). |
| P2-3 Contradiction titles | Fixed | Title is the claim (cut at a word boundary, 90 chars); detail says which doc says it. Generator strings only, ids unchanged. |
| P2-4 Feature link, date | Fixed | Feature links to its Trace page when one exists; date is "5 Aug"; empty date reads "No date". |
| P2-5 Touch targets | Fixed | Confirm, Dismiss, chips, select, commit and Open/Compare links are 44px. |
| P2-6 `alert()` | Fixed | Inline "Could not save. Try again." with `role="alert"` in the row; buttons stay enabled. |
| P2-7 Duplicate h1 | Already handled | The shell already demotes the notes heading; page has one h1 (verified). |
| P2-1 Page length | Partly | Rows are about 115px collapsed, so the page is a third as long. No sticky summary or moved Export (would be a new widget). Export keeps its place with the mock sentence "Confirmed findings can be sent to Commander as a fix sprint." added. |
| P3-3 Focus ring | Page only | `:focus-visible` ring on this page's controls. No global rule. |
| P3-2 Arial fallback | Partly | Kind pill and toggle use Geist. `.btn` and `<select>` inherit globally and are not touched here. |
| P3-1 Footer stamp, P3-4 title size, sidebar order on phone | Not done | Shared shell items, outside this package. Phone sidebar already sits after content (title is now at y=190). |
| 83 KB debug notes block | Not done | Needs a product decision (see below). |
| Row text still shows ISO date in the detail line ("Last edited 2026-08-05") and commit dates | Not done | Comes from vault text; only the Since column is reformatted. |

## Score estimate

Critique about 28/40 (was 20): status feedback restored, keyboard path, plain titles, inline error. Still weak on undo and shortcuts.
Audit about 16/20 (was 11): a11y 3 to 4, responsive 1 to 3, performance unchanged at 2.

## Tests

Run with `.venv/bin/python -m pytest -q`: `test_180__findings_model`, `test_181__findings_page`, `test_134__trace_findings`, `test_202__per_project_urls`, `test_203__nav_per_project`, `test_static_site__88`. 75 passed, 3 failed, all in `test_static_site__88`: `test_ac8_headings_render` (expects `<h2>Section</h2>`, gets `<h2 id="section">`), `test_ac8_headings_never_skip...`, `test_ac10_live_vault_has_no_unresolved_wikilinks` (viral-radar links). None touch findings output; I did not confirm they fail on the base branch. I installed pytest, requests and pyyaml into this worktree's `.venv` to run them.
Browser check script: `ux-pass/lookout/findings/chk.py`.

## Remaining items

- Dismiss is still final with no undo or confirmation.
- No J/K/C/D shortcuts or bulk action.
- Footer stamp placeholder and `.page-title` size (shared shell).
- Trace result-injection glue fix: recorded only, not approved.

## Needs a decision

1. The 83 KB "Wiki debug notes" block still renders in a closed `<details>`. Move it to its own page, or drop it from Findings?
2. Add an undo for Dismiss (needs a reopen action, which is backend)? Today the Dismissed filter can only show them.
3. Should the 3 failing static-site tests be fixed on the base branch? They are not caused by this package.
