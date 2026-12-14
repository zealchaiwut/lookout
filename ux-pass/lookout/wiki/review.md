VERDICT: PASS

# Wiki (B5) review, round 2

Page `/perf-coach/wiki/race-finish-estimate.html`, board `Wiki.dc.html`. Rebuilt with `render_site.py`, measured in Chromium at 1440 and 390, JS on and off, with Tab traversal. Scripts: `ux-pass/lookout/wiki/measure.py`, plus scratch scripts in /tmp.

## Round 1 defect D1: resolved

- `.step-meta a.step-code` and `.wiki-links a` measured 44 px at 1440 (22 elements, computed `min-height: 44px`, `display: flex`).
- At 390 they measure 64 to 105 px because the `file:line` text wraps. None are under 44.
- The inline-flex rule does apply. The round 1 readings of 24 px and 43 px did not reproduce on the rebuilt site.
- Remaining controls under 44 px (unchanged from round 1):
  - `.settings-table a`: 29 links at 24 px (1440) and 43 px (390). pr.md records them as secondary inline source links, which is acceptable.
  - `input[name=supersedes]` in `.q-answer`: 23 px (P2).
  - Shell search input: 21 px (1440) and 23 px (390). Shared shell, out of scope for this page.

## Report P0/P1 status

| # | Issue | Result |
|---|---|---|
| 1 | Layout order | Fixed. `h1` top is y=127 at 1440 (was 1160). The rail is a left column. The page is 5810 px tall (was 8817). |
| 2 | Two navs | Fixed. The app sidebar is hidden on wiki pages. The sibling rail shows "13 more without a wiki yet". |
| 3 | Phone overflow | Fixed. `scrollWidth` is 390 at 390 and 1440 at 1440. The only elements past the right edge are the shell nav and the horizontally scrolling rail (intentional scrollers) and the answer form on phone (see D2). |
| 4 | Display face | Fixed. `h1` is Instrument Serif 400, 48 px at 1440 and 40 px at 390. Step numbers use the serif display face. |
| 5 | Nested `main` | Fixed. `document.querySelectorAll('main').length` is 1. |
| 6 | Targets | Fixed apart from the exceptions listed above. |

## pr.md claims

All claims I could check are true:
- Page heights: 5810 px at 1440 and 11202 px at 390. Width is 390 at 390.
- The step cards are white, with one flagged step: "1 of 18 step disagree with the docs".
- The API schemas sit in a `<details>`.
- The question heading is singular.
- Link colour is `--link`.
- Empty states give a cause and a link ("See which screens exist").

The pr.md wording of row 6 is now accurate. The "1 of 18 step disagree" copy is a grammar slip, not a pr.md claim.

## No JS

- 18 `li.step-card` and the answer form are present with JS off.
- `scrollWidth` is 1440 and 390, the same as with JS on.
- The HTML is identical (54619 bytes) at both widths.
- The formula text is hidden by CSS on verified steps. It stays in the DOM and is shown on `:target`. No JS is involved.

## Keyboard

The first 14 Tab stops all show a visible 2 px solid outline, accent orange on shell controls and link blue on the wiki rail and content. The one exception is the shell search input. It shows `outline: none` with a 3 px ink-coloured box-shadow-style focus ring, which is shared shell behaviour.

## Contrast

Contrast was computed from tokens and not re-measured in a browser.
- Link `#2e5aa8` on paper `#f5f5f5`: about 6.1.
- Muted `#4f5d75` on white: 6.66.
- Flagged-step accent text on its tint: at least 4.5.
- Verified muted text passes.

## Tests

- `pytest -q tests/test_126* 127* 128* 129* 182*`: 35 passed, 1 failed.
  - The failure is `test_126__tunable_values_match_source`, which compares vault line numbers with the external perf-coach checkout (`'# ~1-3% pace...'.startswith(name)`). It is unrelated to this change. It was already failing in round 1 and pr.md records it.
- `pytest -k wiki` over the whole tests directory errors at collection (`tests/test_109`, no `requests` module in the worktree `.venv`). This is an environment problem, not a page issue.

## Remaining defects (none blocking)

- D2 (P2): at 390 the answer form (`form.rv`, label, input, button inside `.q-answer`) extends past the viewport edge. `scrollWidth` stays 390, so the inner row is clipped or scrolls inside its container. Wrap or stack the fields on phone.
- D3 (P2): `input[name=supersedes]` is 23 px tall. Give it `min-height: 44px` (the mock asks 40 px for chips and 44 px for primary controls).
- D4 (P2): on phone, `.wiki-links a` (Map, Diagram, Trace) are narrow, about 28 px wide, with the label touching the border. Add horizontal padding (`padding-inline: 12px`) to fix the width and the tap area.
- D5 (P2): the step code wraps mid-token ("trai/ning_load.py") at 390 because of `overflow-wrap: anywhere`. Prefer breaking after `/`, for example with `<wbr>`.
- D6 (P3): the copy "1 of 18 step disagree with the docs" is ungrammatical. It should read "steps". Check how the count string is built.
- D7 (P3): the phone page is still 11202 px tall. The settings stack is long, as pr.md notes.
- D8 (P3): there is no visible control to reveal the formula on verified steps. The decision is still open.
- D9 (P3): the footer stamp `develop · — · 2026-08-19` is shared and unchanged.

## Scores

Critique 31/40 (was 24):
- Visibility 3
- Match with real world 3
- User control 3
- Consistency 3
- Error prevention 3
- Recognition 3
- Flexibility 3
- Aesthetic 4
- Error recovery 3
- Help 3

Total: 31.

Audit 15/20 (was 11):
- Accessibility 3
- Performance 3
- Responsive 3
- Theming 3
- Anti-patterns 3

No P0 or P1 remains. No regression found. No-JS content is complete.
