VERDICT: PASS

# B8 Diagrams index: review, round 1

Page `/perf-coach/diagrams/index.html`, re-rendered and re-measured on the current tree at 1440 and 390, JS on and off. Shots: `after/rv-1440.png`, `after/rv-390.png`, `after/rv-1440-nojs.png`. Probe: `/tmp/rvm.py`.

## Checks
- **Tests**: `pytest -k "173 or 174 or 214 or 215 or 207 or 208 or 209 or 210 or 211 or 212 or site_crawl"` gives 55 passed, 2 skipped, which matches pr.md.
- **Detector** (`detect.mjs --json`): 3 hits. Geist "overused font" and "single font" are false positives, because Geist is the mock's face and the h1 is Instrument Serif. "Numbered markers" is advisory at line 0, and no numbered markers exist on the page. No true hits.
- **Overflow**: `scrollWidth` is 1440 and 390, so there is no horizontal overflow.
- **Title**: h1 is Instrument Serif at 44 px at 1440 and 34 px at 390. This matches the mock (P1-3 fixed).
- **Touch targets**: filter chips are 40 px high at 1440 and 44 px at 390. Build buttons are 130x40 and 130x44. Spec is met (P2-1 and P2-2 fixed).
- **Phone fold**: the first card is at y=546, down from 902. The h1 is at y=235, down from 634 (P1-1 fixed by A3).
- **Text size**: the smallest text in the cards is 11 px.
- **Contrast**: tokens are unchanged since phase 1 (ink 11.8, muted 6.1, accent 4.7 on paper). Accent on the accent-tint band is lighter than on paper, so it passes. The hardcoded `#666` and `#bf4520` are gone.
- **Keyboard**: tab order follows the DOM: shell, nav, search, resync, sidebar, chips, then Build buttons. Every stop shows a 2 px solid accent outline. The search input uses a 3 px ring and has no outline. That is the shared A2 style, not this page's.
- **Chips with JS**: clicking "Screens" leaves 3 visible cards, and `aria-pressed` moves to `[false, false, true, false]`. The initial state is `true` on "All".
- **No JS**: all 9 cards and both section headings render. The chips are hidden, so there are no dead controls. Build is disabled with the note "Works when served by the local server." The title, lead and sidebar are intact.
- **Card surface and band** (P1-2, P1-5): cards are white with a visible border. The reason and the Build button sit in the tinted band. A missing card is 222 px high against 245 px for a built one, so the grid is no longer lopsided.
- **Reason copy** (P1-4): "training-log.js and training.js make no API calls…" now agrees in number. No data was invented.
- **Grid** (P2-3): 3 screen columns and 4 feature columns at 1440, as in the mock.
- **Chip counts** (P2-5): "All · 9 (5 built)", "System · 1 (0 built)", "Screens · 3 (0 built)", "Features · 5". They are honest, and "Screens · 3" still satisfies the tests.
- **pr.md claims**: every Fixed and Not fixed claim checked out. The "Not fixed" items (P2-4, P3-1, P3-2, P3-3, P3-5) and the two decisions are recorded with reasons.

## Defects
None blocking.
- Nit: on 390 a "Features" sidebar toggle button sits between the nav and the h1. It comes from the shared A3 shell, not this page.
- Nit: thumbnails are faint grey shapes. This is recorded in pr.md as needing new rendering.
- Nit: on 390 the nav row scrolls horizontally and "Diagrams" is clipped. This is shared A3 behaviour, not a regression.

## Scores
- Critique: **31/40** (was 24). Visibility 3, match 3, control 3, consistency 4, prevention 3, recognition 3, flexibility 2, aesthetic 3, recovery 3, help 2 (the run-log explainer is absent and the data gap is recorded).
- Audit: **16/20** (was 13). Accessibility 3 (`aria-pressed`, accent focus, no live-region announcement for filtering), performance 3, responsive 4, theming 3, anti-patterns 3.

No P0 or P1 from the phase 1 report is unfixed. No test fails. The page works without JS. I found no regressions.
