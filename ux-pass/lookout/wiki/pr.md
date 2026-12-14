# Feature wiki (B5): fixes

Page: `/perf-coach/wiki/race-finish-estimate.html`. Files: `wiki_page.py` (markup, copy, inline CSS tokens), `site/assets/lookout.css` between `/* ux:wiki */` markers. No shared shell code, serve_site.py, trace_view.py, API or vault data touched.

## Before / after

| View | Before | After |
|---|---|---|
| 1440, JS on | ![](before/wiki-1440.png) | ![](after/wiki-1440.png) |
| 1440, no JS | ![](before/wiki-1440-nojs.png) | ![](after/wiki-1440-nojs.png) |
| 390, JS on | ![](before/wiki-390.png) | ![](after/wiki-390.png) |
| 390, no JS | ![](before/wiki-390-nojs.png) | ![](after/wiki-390-nojs.png) |

Page height at 1440: 8817 px to 5810 px. At 390: 13172 px to 11202 px, width 424 to 390 (no sideways scroll).

## Issues

| # | Issue | Status | What was done |
|---|---|---|---|
| 1 | Layout order (rail above title) | Fixed | `.wiki-layout` no longer wraps: 216 px rail left, content right, title at the top. Below 900 px the rail becomes a horizontal scroller of the six anchors. |
| 2 | Two navs, 13 dead siblings | Fixed | The app sidebar is hidden on wiki pages only (`.layout:has(.wiki-layout) > .sidebar`). The rail lists siblings that have a page; the rest sit behind "N more without a wiki yet" (details, content stays in the DOM). |
| 3 | Phone overflow and cut-off code links | Fixed | `overflow-wrap: anywhere` on step meta and code links; settings table becomes stacked label/value blocks under 900 px (data-label attributes), Name no longer breaks mid-word on desktop. |
| 4 | Display face | Fixed | Title is Instrument Serif 400 48/1.05; h2 and step numbers use `--font-title` (`--serif` was undefined). |
| 5 | Nested `<main>` | Fixed | `div.wiki-main`. |
| 6 | Targets under 44 px | Mostly fixed | Map/Diagram/Trace (now bordered buttons), step code links, step numbers, rail links, "Answer and record decision" (dark 44 px button), Open the finding, schema toggle: 44 px. Re-measured in Chromium after `render_site.py` (round 2, script `ux-pass/lookout/wiki/measure.py`): at 1440 all 18 `.step-meta` step-code links and the 4 `.wiki-links` links are 44 px (computed `min-height: 44px`, `display: flex`); at 390 they are 64 to 105 px because long `file:line` text wraps, never under 44. The 24 px / 43 px readings in review.md D1 did not reproduce on the rebuilt site, so I made no CSS change. Settings table links are 24 px (dense table, not a primary control; secondary inline source links, recorded as a decision). |
| 7 | Link colour | Done page-scoped | `.wiki-main a` uses `--link`. Accent stays on the flagged step, open question border and the Docs disagree badge. The global change (S8) is not made here. |
| 8 | 17 identical Verified cards | Fixed | White surface cards, formula hidden on verified steps (shown when the step is the `:target`; the flagged step keeps it), "Verified" as muted text, flagged step has 2 px accent border, tinted fill, larger number, solid accent badge. Section lead says "1 of 18 steps disagree with the docs." |
| 9 | API dump | Fixed | The 5 table schemas sit in a `<details>` ("Show 5 tables and their columns"); endpoint table and unavailable reasons stay visible. Markup is in the DOM without JS. |
| 10 | Empty states | Fixed | Screen, history, questions, issues and settings empties give cause and next step; the screen card links to the Screens page. |
| 11 | Shell issues (footer sha, search height, phone nav) | Not fixed | Shared shell, covered by A1-A4 and out of scope. The footer still reads `develop · — · 2026-08-19`. |
| 12 | Hard-coded colours | Fixed | Replaced by `--accent`, `--ok-bg`, `--ok`, `--kind-bug-bg`, `--kind-bug`. |
| 13 | Em dashes | Partly fixed | Replaced in API rendered text (`—` to `·`, empty cell to "none"). The `Wiki — project` heading on the wiki index and em dashes in the vault-sourced markdown are untouched. |
| 14 | Type scale | Partly fixed | Wiki `code` fixed at 12 px. Global `code { .875em }` is shared and left alone. |
| 15 | Templated "What it changes" | Fixed | "Step 13 · Load calibration history" with the step as a link. |
| 16 | Step number aria-label | Fixed | `aria-label="Step N, link to this step"`. |
| 17 | Fonts 500/700 synthesised | Not fixed | Shared string in `render_site.py`. |
| 18 | No back-to-top | Partly fixed | Rail is sticky with its own scroll (`max-height`) so the anchors stay reachable on desktop; no back-to-top link added (no new widget). |

Also: open question heading is singular for one question; visible `:focus-visible` outline in the link colour; transitions only under `prefers-reduced-motion: no-preference`.

## Score estimate

Critique about 31/40 (was 24), Audit about 15/20 (was 11).

## Tests

`.venv/bin/python -m pytest -q` on tests 126, 127, 128, 129, 182: 35 passed, 1 failed. The failure is `test_126__tunable_values_match_source`: it compares the vault wiki line numbers with the external perf-coach checkout, so it does not depend on this change. I did not run the full suite. I installed pytest into the worktree's `.venv`.

## Remaining

- Formula text on verified steps is hidden by CSS until the step is targeted; there is no visible "show formula" control. That is a trade for a quieter list; it needs a decision (below).
- Hiding the app sidebar on the wiki page also removes the "151 suggested features" box there.
- Phone page is still 11,200 px; the settings stack is long.
- Not checked: dark mode, focus-ring contrast in a real browser.
- Trace result-injection glue fix: recorded only, not touched.

## Needs a decision

1. Hide the verified-step formula, or add a per-card disclosure?
2. Keep the app sidebar hidden on wiki pages (the board has one rail only)?
3. Make the link colour `--link` globally (S8)? Only the wiki content area is changed here.
4. Footer sha shows `—` (shared shell).
