VERDICT: FAIL

# Wiki B5 review, round 1

Page: `/perf-coach/wiki/race-finish-estimate.html`, re-measured on the served worktree after `render_site.py`, 1440 and 390, JS on and off. Code reviewed: `wiki_page.py`, `site/assets/lookout.css` (`/* ux:wiki */`).

## Defects (why FAIL)

1. **Phone: the answer form is cut off and "Record decision" cannot be reached.** Open "Answer and record decision" at 390. Measured right edges: `.q-answer form.rv > label` (Supersedes) 246-419, its `input` 246-419, `button` 424-449, on a 390 viewport. The textarea is 59-241 and sits beside the input in a flex row. `html` and `body` have `overflow-x: hidden`, so `scrollWidth` reads 390 but the submit button is entirely off screen, and the input is 23 px tall. Screenshot: `/tmp/rv-q.png` (the field is clipped at the right edge, no button visible). This is the primary action of the page and the area the pr.md calls fixed ("page no longer scrolls sideways", "answer control at least 44 px"). The 44 px rule `.wiki-main .q-answer form, label, textarea, input { max-width: 100% }` in `lookout.css:328` does not stop the row. It needs `flex-wrap: wrap` on `.rv` at phone width, or stacked fields, and a 44 px input/button. The `0 under 44` claim in pr.md is true only for links and summaries; the input is 23 px.
2. **Folded API columns run off the right edge at 1440.** `.cols-more` content is built in `wiki_page.py` `_fold_columns` with `"".join(cols[8:])`, so the `<code>` chips have no whitespace between them and cannot wrap. Measured: `.cols-more code` right edges 1541, 1729, 1831, 2019, 2206 on a 1440 viewport (18 elements past the edge in `measure.py`); `/tmp/rv-cols.png` shows `threshold_pace_seconds_per_km_updated_at max_hr...` cut at the edge for `user_preferences`. The hidden column names are the whole point of the fold ("names stay in the DOM"), so they are visible but unreadable. Join with a space (or `, `) so they wrap, as the first 8 do. Desktop and phone, JS not needed.

Both are small fixes in `wiki_page.py` / `lookout.css`; nothing else blocks.

## Checks that pass

- Tests: `pytest -k "wiki or 182 or 129 or 207..212 or site_crawl"`: 96 passed, 2 failed (`test_126__tunable_values_match_source`, `test_static_site__88::test_ac10_live_vault_has_no_unresolved_wikilinks`). Both are named in pr.md as known; I could not read `/tmp/lookout_dev_failures.txt` from this sandbox, so I did not confirm the list myself. No other failures.
- One `<main>` at 1440 and 390 (was 2). Issue 5 fixed.
- Title Instrument Serif at both widths, h1 top y=127 (1440), 599 (390; the sprint 35 sidebar sits above). Issue 1 and 4 are sprint 35 plus step numbers via `--font-title`. Claims are true.
- No-JS: 1440 height 7764 vs 7731 with JS (the `details` blocks are in the DOM and the form is a real POST), 390 13582, one `<main>`, same content. Page works without JS.
- Targets (links, summaries in `.wiki-main` and `.on-this-page`): 0 under 44 px at 1440 and 390 with all `details` opened. Only form field `INPUT` (23 px) fails (see defect 1).
- Keyboard: Tab runs through the shell, sidebar, and page controls in DOM order; every stop shows a 2 px solid outline (`:focus-visible` rule). No trap.
- Contrast: `--muted` Verified text on `--paper-2` approx 6.1+; step num muted on white card is the same token; accent number on `--accent-tint-2` is above 4.5 per Phase 1 numbers. No new low-contrast pair found (`--soft` not used).
- Settings table: 1440 table 857 in 858 wrapper, no sideways scroll; 390 stacked cards 358 in 358.
- pr.md "Not fixed" list is honest (footer stamp, em dashes, type scale, fonts, back-to-top). Phase 1 P0/P1 items 1-6 are each fixed or recorded as sprint 35 / out of scope, except the two regressions above.
- Em dashes remain in generated API text (20 per Phase 1); recorded, not a defect of this change.

## Scores (re-scored)

Critique /40: 31. Visibility 3, match real world 3 (settings copy shorter), user control 3, consistency 3, error prevention 3, recognition 3 (rail is anchors only), flexibility 2 (still no jump-to-step or back-to-top), minimalist 3, error recovery 4 (empty states give cause and next step), help 4 -> 3 (nothing explains "Docs disagree"), total 30-31; the phone form defect would cost a point on error prevention if counted.

Audit /20: 15. Accessibility 3 (one main, aria-labels, focus, targets; form input 23 px and cut-off button), Performance 3, Responsive 2 (form and folded codes clipped), Theming 3, Anti-patterns 3 (em dashes remain, fonts 500/700 still synthesised).

## Re-review

Fix defects 1 and 2, rerun `/tmp`-style checks: at 390 the `.q-answer` form's right edges must be at most 390 and the button visible; at 1440 `.cols-more code` right edges at most 1440.
