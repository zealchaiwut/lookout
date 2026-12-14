VERDICT: PASS

# Wiki B5 review, round 2

Page: `/perf-coach/wiki/race-finish-estimate.html`, re-rendered and re-measured on the served worktree (1440 and 390, JS on and off, all `details` opened for measuring). Code: `wiki_page.py`, `site/assets/lookout.css` (`/* ux:wiki */`). Board: `Wiki.dc.html`, SPEC Wiki row.

## Round 1 defects: both fixed

1. Phone answer form: at 390 the textarea is 59-353 (h57), the Supersedes input is 59-353 (h44) and the "Record decision" button is 59-173 (h44). Everything sits inside the 390 viewport and every field is at least 44 px (the textarea is 57). Fixed.
2. Folded API columns: with every `details` open, 0 elements in `.wiki-main` or `.on-this-page` extend past the viewport at 1440 or 390 (round 1 found 18 past the edge). Fixed.

## Re-measured

- Overflow: `scrollWidth` is 1440 and 390. The settings table is 858 wide in an 857 wrapper on desktop and 358 in 358 on phone (stacked cards). No sideways scroll.
- Landmarks: 1 `<main>` at both widths, JS on and off (was 2).
- Targets: 0 of the `.wiki-main` links, summaries, buttons and fields and `.on-this-page` links are under 44 px, at 1440 and 390 (phase 1: 46 of 65 under 24).
- Type: h1 is Instrument Serif, 44 px at 1440 (mock 48) and 34 px at 390. h1 top is y=127 at 1440, so the sprint 35 two-column layout holds. At 390 it is y=599 because the sidebar stacks above, which is a sprint 35 decision.
- Keyboard: 30 Tab presses go through the shell, the sidebar and the page in DOM order. Every stop has a 2 px solid outline, except the shell search input (outline none, 3 px box-shadow ring). That input belongs to the shared shell, not to B5.
- No JS: 1 `main`, 54 KB of HTML, step cards and "Answer and record decision" are present. Heights are 7764 at 1440 and 13530 at 390. The form is a real POST and the folded columns are plain `details`. The page is complete without JS.
- Detector (`detect.mjs`): 4 findings, the same set as phase 1. Overused font and single-font are the shared shell (Geist) and a detector artefact. There are 19 em dashes, down from 20, and they come from vault-generated `file — path` text; pr.md records this as not fixed. The numbered-section-markers finding is a false positive, since the steps are an ordered calculation.
- Contrast, from the tokens: link `#2e5aa8` on paper 6.13. Ink on paper 11.82. Muted on paper 6.11. The flagged step's accent on its tint is 4.53 (above 4.5, and phase 1 passed it). No failures.
- Screenshot at 390 (`/tmp/rv-390.png`): no clipping. Step cards are white, the flagged step is distinct, and the settings render as stacked cards.

## pr.md claims checked

- Single `<main>`, targets 44 px, no phone overflow, folded columns, answer form stacked: all true (numbers above).
- "Already fixed by sprint 35" (layout, serif title, blue links, one sibling list): true on the current page.
- Tests: `pytest -k "wiki or 182 or 129 or 207..212 or site_crawl"` gives 96 passed, 2 failed, 2 skipped. The two failures are `test_126__tunable_values_match_source` (a source-line lookup in an external repo) and `test_static_site__88::test_ac10_live_vault_has_no_unresolved_wikilinks`. Both are named in pr.md as known. I could not read `/tmp/lookout_dev_failures.txt` from this sandbox, so I did not confirm that list myself. Neither failure touches wiki markup or CSS. No new failures.
- The helper files `measure.py`, `edit.py`, `ins.py` and `css.txt` are still in this folder. pr.md says to delete them before committing.

## Remaining, not blocking

- h1 is 44 px against 48 in the mock (nit).
- The unfixed items are recorded in pr.md with reasons: footer stamp, sidebar width, Geist weights, the em dashes in generated text, the type scale, and "no history to check" (the replaces chip and superseded styles were never seen with data).
- The Trace result-injection glue fix is recorded only, as instructed.
- No P0 or P1 from `report.md` is unfixed. P1 issues 1 and 2 were fixed by sprint 35 and issues 3, 5 and 6 by this work. P2 issues 7 to 10 and 15 and 16 are fixed. Issues 11 to 14, 17 and 18 have recorded reasons.

## Scores

Critique 30/40 (phase 1: 24). Visibility 3, match to the real world 3 (the settings copy is shorter, but the formulas remain), control 3, consistency 3, error prevention 3, recognition 3, efficiency 2 (no jump to step), minimalism 3, error recovery 3 (empty states now give cause and next step), help 2 (a note explaining "Docs disagree" is still missing).

Audit 15/20 (phase 1: 11). Accessibility 3, performance 3, responsive 3, theming 3 (old hard-coded colours remain but are overridden), anti-patterns 3 (the em dashes and the shared font remain).
