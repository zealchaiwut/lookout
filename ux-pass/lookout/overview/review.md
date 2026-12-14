VERDICT: FAIL

# B7 Overview review, round 1

Re-measured `/perf-coach/index.html` on the current tree at 1440 and 390, JS on and off (`rv-l1440.png`, `rv-l390.png`, `rv-n1440.png`, `rv-n390.png`, scripts `rv-measure.py`, `rv-measure2.py` in this folder). Tests: `pytest -k "start_here or how_it_runs or data_sources or project_home or test_207..212 or site_crawl or features"` gives 113 passed, 2 skipped, no failures. Detector on `page.html`: 2 warnings (Geist overused, single font), both known false positives as in the Phase 1 report.

## Root cause of most defects: stylesheet order

`site/perf-coach/index.html` loads `../assets/lookout.css` (line 10) BEFORE `../style.css` (line 11). `style.css` contains `project_home.CSS`. The new `/* ux:overview */` block lives in `lookout.css`, so every rule there with the same specificity as a `project_home.CSS` rule LOSES. Only rules with higher specificity (`.project-home h1`, `.content .ph-card a`, `.ph-text`, `.ph-start`, `.ph-num`, `.ph-arrow`, `.ph-cause`) take effect. The author did not check computed styles.

## Defects

1. **P1-2 not fixed, and pr.md says it is.** Computed background at 1440 (JS on and off):
   - `.ph-chip`, `.ph-card a`, `.ph-rt`, `.ph-feat`, `.ph-sources`: all `rgb(245,245,245)`, the same as the page. Border `rgb(217,220,227)` (`--rule`), not `--rule-solid`.
   - Only `.ph-start` is white. The cards inside it are grey on white, so the panel reads inverted from the mock.
   - Card radius is 8px, not 12px. The grey chips and the side Data sources section also lack the card surface the mock uses (`.ph-side section` rule loses to `.ph-sources`).
   - Fix: raise specificity (e.g. `.project-home ~ ... ` or `.ph-layout .ph-feat`) or move the rules after `project_home.CSS`.
2. **P2-2 not fixed, and pr.md says it is.** `.ph-strip` computes `display:flex` (the grid rule loses). `.ph-rt` widths are still 240/175/181/205 with `max-width:240px`. At 1440 the fourth box ("Background jobs") wraps alone to a second row (x=312, y=768); at 390 the four boxes have four different widths. Arrows are hidden correctly, but the equal-column strip is not in effect.
3. **Touch target claim is false for "Open Resync".** `.ph-act` links measure 83x38 px at both widths (needs 44). `.content .ph-cause a` pads 10px, giving 38. pr.md says "Resync action links ... now have a 44px hit area". Also still small: nothing else in the content column measured below 44 (feature links 44, cards 44, "Open system diagram" 44, sha link 44 via padding).
4. **P1-5 only partly done.** Journal (missing) has no action link (its fix text says "Add a journal entry", no Resync word), so one of three missing rows has no action. The mock gives each row one. Code index and Spec pack got "Open Resync" as a plain link to `resync.html`, not the slide-over (recorded as a decision question, acceptable).
5. **Start here alignment (minor).** At 1440 the accent card has a one-line title and the second card three lines. Card 1 text sits vertically in the middle and numerals do not share a baseline (`1` looks tiny next to the 2.1rem rule, computed `align-items` overridden to flex-start only for some). Numerals read about 13px in the shot, not 2.1rem serif: `.ph-num` font rule is overridden by `.ph-card a` colour/size in the page CSS. Visible in `rv-l1440.png` at y=500.

## Verified as true

- h1 is Instrument Serif 52px (1440) and 38.4px (390). P1-1 fixed.
- Phone: content first (h1 near the top), no horizontal scroll (scrollWidth 390). P1-4 fixed by sprint 35, as claimed.
- Start here sub-line, feature summary dedupe and 2-line clamp, muted empty line with top rule, `--ok` dot, `--ink-2` replaced by `--muted`: present in the rendered page.
- No JS: all content identical, no-JS and JS-on layouts match (same measurements). Pass.
- Keyboard: 24 tab stops traversed in logical order (brand, switcher, nav, search, Resync, sidebar tabs and tree, Review suggestions, sha, card 1, card 2, diagram, feature links). Focus ring is solid 2px on every link and button; the search input has `outline:none` with a 3px shadow ring (shared, not B7).
- Contrast: muted `#4f5d75` on `#f5f5f5` 6.11, on white about 7.0; link blue `#2e5aa8` on `#f5f5f5` above 6; accent `#bf4520` numerals on white 5.14. All pass AA.
- Reduced motion respected (transition wrapped in `no-preference`). No side stripes, gradient text, glass or em dashes in the diff.

## Scores (re-measured)

Critique: 28 / 40 (was 26; hierarchy better, surfaces and strip unchanged in effect). Audit: 15 / 20 (was 14; responsive 2, theming 3 as before, accessibility 3 with the 38px links).
pr.md estimate of 31 / 17 is not supported.

## Why FAIL

P1-2 (a P1 from the report) is unfixed while pr.md claims it fixed, and P2-2 and the 44px claim are likewise untrue. No test fails and the page works without JS.

## What to do

Put the overview rules where they win (append them to `project_home.CSS` in `project_home.py`, or raise specificity), then re-measure computed `background-color` of `.ph-chip`, `.ph-card a`, `.ph-rt`, `.ph-feat`, `.ph-sources` (expect `rgb(255,255,255)`), `.ph-strip` display (grid), `.ph-rt` widths (equal), and `.ph-act` height (>=44). Re-run the test list above, since moving CSS can touch test_168/test_169 expectations.
