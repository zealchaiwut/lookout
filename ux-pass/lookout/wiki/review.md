VERDICT: FAIL

# Wiki (B5) review, round 1

Page `/perf-coach/wiki/race-finish-estimate.html`, board `Wiki.dc.html`. Re-rendered with `render_site.py`, measured in Chromium at 1440 and 390, JS on and off.

## Why FAIL

P1 #6 (content targets under 44 px) is not fixed as pr.md says. One defect, below. Everything else checks out.

### D1 (P1, pr.md claim false): step code and step links are 24 px high on desktop, 43 px on phone

- Selector: `.step-meta a.step-code`, with the `Step N` links beside them (also `.step-meta code`).
- CSS: `.wiki-links a, .step-meta a, .step-meta code { min-height: 44px; display: inline-flex }`.
- Measured at 1440: 29 links in this class are 24 px high. At 390 they are 43 px, so they miss 44 by 1 px.
- pr.md row 6 says these "are 44 px" and notes only that the settings table links are 24 px. The 24 px figure is a 17-19 px to 24 px improvement. Row 6 also admits the sizes "were not re-measured in a browser".
- The `.step-meta` rule in `wiki_page.py` `CSS` is probably overriding the `lookout.css` min-height by order or specificity. I did not trace it.
- Fix: raise specificity (`.step-card .step-meta a`) and make the rule effective. Alternatively, record that these inline source links are secondary, give a reason, and correct pr.md.

## Other measured results

| Check | Result |
|---|---|
| Layout (P1 #1) | Fixed. Two columns at 1440, h1 at y=127 (was 1160), page 5810 px (was 8817). At 390 h1 is at y=279 (was 1622), page 11202 px. |
| h1 face (P1 #4) | Fixed. Instrument Serif 48 px at 1440, 40 px at 390. |
| Nested `main` (P1 #5) | Fixed. 1 `main` element. |
| Phone overflow (P1 #3) | Fixed. `scrollWidth` is 390 (was 424). The 8 elements past the edge are shell header links and the rail scroller, both inside their own scroll containers. Settings stack as label/value blocks. |
| Nav (P1 #2) | Fixed. Siblings with a wiki page are links. "13 more without a wiki yet" is a `<details>` and stays in the DOM. The app sidebar is `display:none` here, which is a recorded decision point. |
| Link colour (P2 #7) | `.wiki-main a` computes to `rgb(46,90,168)` (`#2e5aa8`, 6.13 on paper). Accent is kept for the flagged step. |
| Contrast | Passes. White on `--ink` for the button and the current rail item is 11.8. The accent badge uses `--on-ink` on `--accent`, which pr.md reports at 4.7+. I did not recompute it. |
| Touch targets, other controls | Map/Diagram/Trace, "Answer and record decision", rail links, "Open the finding" and the schema toggle are 44 px. Settings table links are 24 px (disclosed, dense table). |
| Keyboard | Tab order is topbar, then rail, then content. Every stop shows a 2 px solid outline, including at 390. The search input shows none, but that is shell code. |
| No JS | Page height and width are identical with JS off, at both widths (5810 and 11202). The schema `<details>` and the answer form work without JS. |
| Verified formula hidden | Only 1 formula is visible, on the flagged step. `:target` reveals the others. This is a decision point, not a defect. Formulas stay in the DOM. |
| Em dashes | 1 left in the page, in the vault-sourced content. Declared in pr.md as partly fixed. |
| Detector (`detect.mjs`) | 3 findings: overused-font (Geist, shared), single-font (artefact), numbered-section-markers (the steps are a real ordered calculation). Was 4. Em-dash-overuse is gone. |
| Reduced motion | The only transition sits under `prefers-reduced-motion: no-preference`. |
| Side-stripe, gradient and glass | None. |

## Tests

- `tests/test_126,127,128,129,182`: 35 passed, 1 failed. The failure is `test_126__tunable_values_match_source`, a comparison with the external perf-coach checkout, as pr.md says. The diff does not touch its inputs.
- `tests/test_site_crawl.py`, `test_site_readability.py` and `test_static_site__88.py`: 3 failed. They are `ac8_headings_render`, `ac8_headings_never_skip_a_level` and `ac10_live_vault_has_no_unresolved_wikilinks`. They fail on heading `id` attributes and viral-radar wikilinks, in markdown rendering and vault data that this diff does not change (only `wiki_page.py` and the `/* ux:wiki */` block). Treat these as pre-existing. The orchestrator can confirm on `main`.
- `-k wiki` across `tests/` stops at a collection error, `test_109` (`requests` is missing from the `.venv`). That is environment, not this change.

## Scores (re-scored)

Critique **30/40** (was 24; pr.md estimates 31).

| Heuristic | Score |
|---|---|
| 1 Visibility of system status | 3 |
| 2 Match system / real world | 3 |
| 3 User control and freedom | 3 |
| 4 Consistency and standards | 3 |
| 5 Error prevention | 3 |
| 6 Recognition rather than recall | 3 |
| 7 Flexibility and efficiency | 3 |
| 8 Aesthetic and minimalist design | 3 |
| 9 Error recovery | 3 |
| 10 Help and documentation | 3 |

Audit **15/20** (was 11).

| Dimension | Score |
|---|---|
| Accessibility | 3 |
| Performance | 3 |
| Responsive | 3 |
| Theming | 4 |
| Anti-patterns | 2 |

Accessibility loses a point for D1.

## To pass

1. Fix D1, or record a reason and correct pr.md row 6.
2. Re-measure the targets in a browser. The pr.md figures came from reading the CSS, not from a browser.
