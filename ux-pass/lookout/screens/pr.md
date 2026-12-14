# Screens (B4): fix report

Files changed: `screens_page.py`, `site/assets/lookout.css` (between `/* ux:screens */`), `site/assets/lookout.js` (Screens block only). No backend, API or vault change.

## Before / after

| State | Before | After |
|---|---|---|
| Populated 1440 | ![](before/populated-1440.png) | ![](after/populated-1440.png) |
| Populated 390 | ![](before/populated-390.png) | ![](after/populated-390.png) |
| Populated 1440, no JS | ![](before/populated-1440-nojs.png) | ![](after/populated-1440-nojs.png) |
| Empty 1440 | ![](before/screens-1440.png) | ![](after/screens-1440.png) |
| Empty 390 | ![](before/screens-390.png) | ![](after/screens-390.png) |
| Empty 390, no JS | ![](before/screens-390-nojs.png) | ![](after/screens-390-nojs.png) |

Populated shots use a synthetic fixture (`fixture.py`, real `screens_page.build()`, grey placeholder PNGs). Fixture output dirs are scratch and not for commit.

## Issues

| Id | Result | What was done |
|---|---|---|
| P1-1 dead controls without JS | Fixed | Viewport switch and filters are hidden unless `lookout.js` sets `sc-js` on `<html>`. Without JS only the Desktop grid shows (no stacked Phone grid). Empty-state "How capture works" is a `<details>`, works without JS. |
| P1-2 Before/after dead link | Fixed | The link is rendered only when the compare section exists (previous PNG present). |
| P1-3 dark mode hex | Fixed | All hard-coded colours replaced by tokens (`--rule-soft`, `--paper-2`, `--ok-bg`, `--ok`, `--kind-bug*`, `--accent-tint-2`, `--rule-solid`). Page CSS moved out of the generator string into `lookout.css`; `screens_page.CSS` is now empty. Dark was checked from tokens, not screenshotted. |
| P1-4 phone targets | Mostly fixed | Switch buttons 44 px, card and missing-card links 44 px high, chips use shared `.chip` (40 px, 44 px under the shared phone rule). Grid is one column at 390 (phone grid two). Shell and sidebar targets are shared and untouched. |
| P2-1 title | Fixed | `class="page-title"` (Instrument Serif). Lead copy now matches the mock. |
| P2-2 grid width | Fixed | `[data-sc]` wrapper exempt from the 72ch cap; 3 columns at 1440. The `.sc-bar`, `.sc-box` were already exempt. |
| P2-3 empty state list | Fixed | Left-aligned steps, heading no longer centered. |
| P2-4 empty-state config box | Fixed | Collapsed into a `<details>` under the steps. |
| P2-5 placeholder copy | Fixed | "Source · UAT" chip hidden without a `base_url`; `/plans/{plan_id}` titled "Plan detail"; config sample labelled "Example values" when no `base_url`. |
| P2-6 state and zero results | Fixed | `aria-pressed` set in markup on switch and filters; filters with a count of 0 are disabled; a "No screens match this filter" message shows if a filter ends empty. |
| P2-7 images | Fixed | Compare images lazy with width/height and `decoding="async"`; card images get width/height. |
| P3-1 card layout | Fixed | Badge at the far edge, 13 px links. |
| P3-2 one-off CSS | Partly | Chips and tokens are shared now; `.sc-box`, `.sc-missing` stay page classes (they differ in border and dashed style). |
| P3-3 shell at 390 | Not done | Shared (A3 scope). |

Not fixed or only partly matching the mock: caption chip inside the frame; the compare header as one row with linked commit hashes; two-column "How capture works"; the mock "test athlete" login copy (copy differs from the generator's real behaviour); Source and Signed-in chips unverified (the fixture has no `uat` config).

## Score estimate

Critique about 31 / 40 (from 24). Audit about 16 / 20 (from 11). Estimates, not re-measured with the tooling.

## Tests

Not run. The worktree `.venv` has no pytest and the system Python 3.9 cannot import the repo (`X | None` syntax). Running other interpreters needed approval that was not available. Relevant tests when run elsewhere: `tests/test_187__screens_page.py`, `tests/test_215__screens_diagram_cards.py`. Expected risk: test_187 asserts "Source · UAT http://uat.test" (still present when `base_url` is set) and the `<ol>` and `data-sc-empty` markers (kept). The h1 now carries a class, and the CSS was moved from the `<style>` string (the `sc-grid` check in the empty test uses markup, not CSS).

Verified by screenshots: populated and empty states at 1440 and 390, JS on and off. Not clicked: Start resync.

## Remaining

- Dark mode not screenshotted.
- Tests above need to be run.
- The `fixture.py` base URL was edited to this worktree's port (scratch tooling).

## Needs a decision

- Keep the sidebar on Screens (SPEC allows it) or go full width like the mock board.
- Disabled zero-count filters: keep, or leave them pressable and rely on the empty message.
- The mock's "test athlete" login copy is not backed by data; left as the real login order.
