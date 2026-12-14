# B1 Findings triage: fixes

Page `/perf-coach/findings/index.html`. Board `docs/design/ui-v2/Findings.dc.html`. Not committed.

## Before / after

| View | Before (develop after sprint 35) | After |
|---|---|---|
| 1440, JS on | ![](before/findings-1440.png) | ![](after/findings-1440.png) |
| 390, JS on | ![](before/findings-390.png) | ![](after/findings-390.png) |
| 1440, no JS | ![](before/findings-nojs-1440.png) | ![](after/findings-nojs-1440.png) |

Page height: 1440 px wide went from 5,323 px to 5,417 px (the first row is now open); 390 px wide from 10,531 px to 11,682 px because actions are now 44 px full-width buttons. Page length was not reduced (see not fixed).

## Re-measured on current code

| Issue | State on current develop |
|---|---|
| P0-1 JS crash `doc is not defined` | Already fixed by sprint 35 (the script uses `document`, no page error, `finding-sink` iframe exists). Left as is. |
| P0-2 actions unreachable, text overlap at 1440 | Already mostly fixed by sprint 35 (table 1088 px wide, buttons visible, no scroll). Remaining: grid columns tuned to the mock (170 / 1fr / 190 / 90 / 220); title and Feature no longer touch. |
| P1-1 phone strip | Already fixed by sprint 35 (stacked rows, no 900 px strip). Remaining fixed here: full-width 44 px Confirm and Dismiss side by side, table no longer scrolls inside itself. |
| One h1 | Already fixed (the notes heading is demoted to h2). |

## Fixed in this package

- Row expand is a real `<button class="finding-toggle">` with `aria-expanded` and `aria-controls`, a caret, 44 px high, visible focus ring. The first row opens by default (shows "Biggest changes since the doc was edited"), others collapse. No JS: all rows expanded, caret and button affordance hidden. (`findings.py` `_row`, `lookout.js`, CSS)
- Chip state: chips grouped in `role="group"` with labels "Status" and "Kind", separator `aria-hidden`; `aria-pressed` already toggled. Chips are hidden without JS so there are no dead controls. Chip and select height 44 px.
- Row state: no "new" pill. A badge shows only "Confirmed" or "Dismissed", updated in place after an action. `data-status` still carries the raw value.
- Titles: "Code contradicts doc" rows read "<file>: comment and code disagree" when doc and code are the same file, otherwise "<doc> and <code> disagree" (round 2, D1; `findings.py` `_contradiction_finding`). The claim stays in the detail line.
- Dates: short form ("5 Aug") with `<time datetime>`; empty ones read "No date".
- Feature is a link to its Trace page when one exists (`linked` argument, passed from `render_site.py`).
- Error: the blocking `alert()` is replaced by a `role="alert"` inline message in the row: "Could not save this change. Try again." No mention of serve_site.py.
- Kind badge: pill, Geist 13/500, scoped to the findings page only. Round 2 (D2): the invalid `font: ... var(--font-body, inherit)` shorthand is now longhands (13px, 500, 1.3, inherit family); the same undefined-var font-family on the filters and action buttons is now `inherit`.
- Touch targets: Confirm, Dismiss, chips, select, expander and links in the expanded panel are 44 px.
- Footer: adds "Confirmed findings can be sent to Commander as a fix sprint." and `aria-live` on the Showing count.
- Form controls inherit the body font in this page.

## Not fixed (and why)

- Page length (39 rows, no grouping or pagination): needs a new widget or a data decision, out of scope.
- Dismiss has no undo or confirm: would be new behaviour; the intro line already says it is final.
- 83 KB debug notes block still in the page: size belongs to `trace_view.py`, which is not to be touched.
- Kind badge is page-scoped, the shared `.kind` rule is unchanged.
- Titles for the 37 "Doc out of date" rows still lead with the doc path ("README.md is 6 commits behind the code"). This is a plain sentence and `test_180` pins the wording.
- Footer stamp placeholder dash and global `.page-title` size (shared shell).
- Keyboard shortcuts J/K/C/D: new feature.

## Score estimate

Critique about 28/40 (from 20, sprint 35 already moved it to about 24). Audit about 15/20 (from 11).

## Tests

`pytest -q tests -k "180 or 181 or 134 or 207 to 212 or site_crawl or render_site"`: 66 passed, 2 skipped (round 2, including findings tests). Manual probe at 1440 and 390: no page errors, 1 h1, 44 px buttons, 38 rows collapsed and 1 open, toggle buttons present. I did not click Confirm or Dismiss (they POST).

## Remaining items

- Check `tests/test_site_crawl` again after the orchestrator merge.
- The Trace result-injection glue fix is not approved; recorded only.

## Needs a decision

1. Should the "Doc out of date" titles lead with the claim in plain words instead of the path? That changes the pinned title wording in test_180.
2. Should the debug notes move to their own page to cut the 83 KB?
3. Should Dismiss get an undo (a "Dismissed" filter row that can reopen)? That needs a new backend action.
