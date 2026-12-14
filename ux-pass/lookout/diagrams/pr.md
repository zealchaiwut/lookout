# B8 Diagrams index: phase 2b

| View | Before | After |
|---|---|---|
| 1440, JS on | ![](before/diagrams-1440.png) | ![](after/diagrams-1440.png) |
| 390, JS on | ![](before/diagrams-390.png) | ![](after/diagrams-390.png) |
| 1440, no JS | ![](before/diagrams-1440-nojs.png) | ![](after/diagrams-1440-nojs.png) |

Files: `diagrams_index.py`, `site/assets/lookout.css` (between `/* ux:diagrams */` markers), `site/assets/lookout.js` (chip handler), `tests/test_173__diagrams_index.py` (h1 assertion now matches `class="page-title"`).

## Fixed
- **P1-2 card surface**: cards use `--paper-2`, `--rule` border, thumbnail band on `--paper` with 150 px height (mock). Hardcoded `#666`/`#bf4520` and the `--bg/--text/--border` aliases are gone (P3-4).
- **P1-3 title**: `<h1 class="page-title">` (Instrument Serif 40 px). Lead is 16 px and gains a sentence on "not built" cards. The mono crumb was not present on the current branch.
- **P1-4 reason copy and grammar**: "training-log.js and training.js make no API calls..." (subject/verb agreement, "and" list). Existing fallback and unresolved-call wording kept; no data invented.
- **P1-5 missing cards**: reason and Build button now sit in the accent-tinted band; kind line reads "Screen · not built". Card height drops to match built cards.
- **P2-1 chips**: now `.filter-chip` with `filter-chip--active` and `aria-pressed` (JS keeps both in sync); 40 px (44 on phone). Without JS the chips are `hidden`, so no dead controls (all cards show).
- **P2-2 Build button**: `.btn .btn-secondary` (40 px, accent outline and text, weight 600) plus a note "Works when served by the local server." explaining why it is disabled in the static site.
- **P2-3 grid columns**: the grids already escaped the 72ch cap (sprint 35). Screen grid is now 340 px min (3 columns at 1440), system/feature grid 240 px min (4 columns).
- **P2-5 chip counts**: "All · 9 (5 built)", "System · 1 (0 built)", "Screens · 3 (0 built)"; "Features · 5" when all are built. Totals unchanged so tests on "Screens · 3" hold.
- **P2-6 focus**: `.dx-card:focus-visible` accent ring; chips and buttons already covered by the shared `:focus-visible` rule.

## Already fixed by sprint 35 or the shared packages
- P1-1 phone content below the fold (A3 shell): the page now starts at the title on 390; the sidebar is no longer stacked above it.
- Shared focus rule for `.chip/.filter-chip/.btn` (A2).

## Not fixed
- P2-4 section title "Training Log" from the file name: the mock's "Training screen" is not derivable from data; not invented.
- P3-1 kind label on screen cards: kept, it also carries "not built" status (accessibility; colour is not the only signal).
- P3-2/P3-3 thumbnail focal accents, ink border on the system card: polish, out of scope.
- P3-5 footer sha: data gap, shared, do not invent.
- Mock's "opening a missing diagram" explainer with the run-log command and the "see why in run log" link: no run-log URL exists in the data; no new widget.

## Score estimate
Critique about 31/40 (was 24), audit about 16/20 (was 13).

## Tests
`pytest -k "173 or 174 or 214 or 215 or 207 or 208 or 209 or 210 or 211 or 212 or site_crawl"`: 55 passed, 2 skipped. Only change to a test: test_173 h1 assertion (class added). The `dx-missing { border: 2px dashed` rule stays in the generator CSS for test_174.

## Remaining
- Thumbnails strip all text so built cards look alike; a focal-box treatment would need new rendering.

## Needs a decision
- Should the System card be built by default so it shows as built (mock) instead of "not built" on this vault? Needs data, not UI.
- Approve adding a run-log link target for missing cards (needs a route, backend).
