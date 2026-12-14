VERDICT: PASS

# B7 Overview review, round 2

Re-measured `/perf-coach/index.html` after a fresh `render_site.py`, at 1440 and 390, JS on and off (`rv2-l1440.png`, `rv2-l390.png`, `rv2-n1440.png`, `rv2-n390.png`). No code was changed by me.

## Round 1 defects: now fixed (computed values)

- Surfaces: `.ph-chip`, `.ph-start`, `.ph-card a`, `.ph-rt`, `.ph-feat`, `.ph-sources` all compute `rgb(255,255,255)` with border `rgb(201,205,214)` (`--rule-solid`). The accent card has the accent border `rgb(191,69,32)` on all four sides, not a stripe.
- h1: Instrument Serif, 52px at 1440 and 38.4px at 390 (mock 52px serif). `.ph-num` is 33.6px Instrument Serif (mock 34px).
- Touch targets: every `.ph-layout a` and `summary` is at least 44px high at both widths (the list of smaller ones is empty). `.ph-act` is 83x44.
- How it runs: four equal 164x111 boxes in one row at 1440, a 2x2 grid of 175x111 at 390. There are no orphan arrows.
- No horizontal scroll: scrollWidth is 1440 and 390.
- Phone: the title is near the top (the content comes before the sidebar). The sprint 35 layout is intact, with the aside grid at 1440.

## Checks

- Detector on `page.html`: 2 warnings, "overused font Geist" and "single font". Both are the known false positives (Geist is the SPEC font, and the serif is applied to h1).
- Contrast: `.ph-act` and card links (`rgb(46,90,168)`) on white are about 6.5:1. Muted text on white passes. The `--ok` dot is theme-aware.
- Keyboard: tab order is brand, switcher, the 7 nav items, search, Resync, then the sidebar. Every stop shows a solid 2px outline. The search input has `outline: none` and a 3px box-shadow, which is a shared-shell item and was left alone.
- No JS: all sections are present (Resync, perf-coach, Start here, How it runs, Main features, Data sources). Body text is about 1950 chars in both modes, and there is no overflow.
- Copy: no em dash was added. The one em dash in `project_home.py:201` is not part of this change (the diff of the fix commits adds none). No gradient text, glass or side stripes in the `ux:overview` block (`lookout.css` 315-358). The transition is under `prefers-reduced-motion: no-preference`.
- Tests: `-k "start_here or how_it_runs or data_sources or project_home or test_207..212 or site_crawl or render_site or features"` gives 115 passed, 2 skipped, 0 failed.
- pr.md claims: the Fixed, Round 2 and Not fixed claims match what I measured.

## Remaining defects (none P0/P1)

1. P2, `.ph-card a` (card 1): with no sub-line, the card keeps the height of its neighbour (about 100px), so it has an empty lower half at 1440. This is cosmetic.
2. P2, `.ph-feat` (Activity sync, Week board, Coach week import): when the summary is hidden, the card holds only a title and a Trace link, and it stretches to the row height. This is acceptable.
3. P2, Data sources, Journal row: no action link. The reason is recorded in pr.md (no Resync step in the copy and no target page).
4. P3, "Open system diagram" is followed by about 80px of gap before "Main features" (1440). Spacing is slightly loose.
5. P3, shared and recorded as out of scope: footer sha dash, search `outline: none`, duplicated sidebar styles, Google Fonts blocking.

## Scores

Critique: 33 / 40 (Good)

| Heuristic | Score |
|---|---|
| Visibility of system status | 3 |
| Match with the real world | 3 |
| User control and freedom | 3 |
| Consistency and standards | 4 |
| Error prevention | 3 |
| Recognition rather than recall | 3 |
| Flexibility and efficiency | 3 |
| Aesthetic and minimalist design | 4 |
| Error recovery | 3 |
| Help and documentation | 4 |

Audit: 17 / 20 (Good)

| Dimension | Score |
|---|---|
| Accessibility | 4 |
| Performance | 3 |
| Responsive | 4 |
| Theming | 4 |
| Anti-patterns | 2 |

Anti-patterns is 2 because of the two detector warnings, which are known false positives, and the shared `outline: none` on search.
