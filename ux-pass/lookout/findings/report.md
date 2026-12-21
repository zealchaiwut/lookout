# Findings triage: Phase 1 diagnosis (perf-coach)

Page: `/perf-coach/findings/index.html`. Mock: `docs/design/ui-v2/Findings.dc.html`. Register: product.
Sources: `findings.py` (`render_page` L366-399, `_row` L328-363), `site/assets/lookout.css` L159-185, `site/assets/lookout.js` L464-536, shell and container in `render_site.py` (`.content`/`.inner` template ~L1823, CSS ~L1196), `site/style.css` L58.
Evidence files in this folder: `shots/`, `measure.py`, `probe.py`, `page.html` (saved render). No code was changed.

Shots (all in `ux-pass/lookout/findings/shots/`):
- `desktop-1440.png` (full page, 1440x16017), `desktop-1440-top.png`, `desktop-1440-bottom.png`
- `phone-390.png` (full page, 390x25910), `phone-390-top.png`, `phone-390-bottom.png`
- `nojs-1440.png`, `nojs-390.png` (JavaScript off)

Live data measured: 39 findings (37 "Doc out of date", 2 "Code contradicts doc", 0 "Possible bug"), 39 to triage, 0 confirmed, features: training-load 26, plan-matching 7, race-finish-estimate 6.

## Scores

### Critique (Nielsen), 20/40, Acceptable

| # | Heuristic | Score | Key issue |
|---|---|---|---|
| 1 | Visibility of system status | 2 | Confirm/Dismiss give no inline feedback: the JS handler crashes (I1), so each click is a full POST + 303 reload of a 16,017 px page. Counts and "Showing N of N" are only live in the happy path. |
| 2 | Match system / real world | 2 | "Code contradicts doc" titles read "<path> says something the code does not do" (mock: a plain sentence). The row status badge says "new" while the filter says "To triage". Dates are ISO (`2026-08-05`), the mock uses "24 Nov". |
| 3 | User control and freedom | 2 | Dismiss is final ("never come back") and has no confirm or undo. A status filter exists, but there is no way to reopen a dismissed row. |
| 4 | Consistency and standards | 2 | Kind badge is a 6 px mono tag; the mock and SPEC use a 999 px pill in Geist. Filter chips lack `aria-pressed`. |
| 5 | Error prevention | 2 | The Dismiss button sits next to Confirm, 8 px apart, and is irreversible. Without JS, the table clips the actions so a user cannot reach them (I2). |
| 6 | Recognition rather than recall | 3 | Filters are visible. The feature name is plain text, not a link (mock: link). Expand affordance is only a hidden click on the row. |
| 7 | Flexibility and efficiency | 1 | No keyboard path: rows are expandable only by mouse click on a non-focusable `div`. No J/K/C/D shortcuts. 39 rows, no bulk action. |
| 8 | Aesthetic and minimalist design | 2 | Table is squeezed into 716 px so every finding is 190-445 px tall. 16,017 px of scroll on desktop and 25,910 px on phone. |
| 9 | Error recovery | 2 | Failure produces `window.alert("Could not save. Is the site served with serve_site.py?")`: names a deployment detail and blocks. |
| 10 | Help and documentation | 2 | The intro line is good. There is no explanation of what Confirm does (it only writes a review line, then Export builds a file). |
| **Total** | | **20/40** | Acceptable. |

### Audit, 11/20, Acceptable

| # | Dimension | Score | Key finding |
|---|---|---|---|
| 1 | Accessibility | 2 | Contrast passes (see Measurements). Row toggle is a `div` with no role, tabindex or `aria-expanded`. Filter chips have no pressed state. Status change is not announced. Default Chromium focus ring only (`outline: auto 1px`). |
| 2 | Performance | 2 | 197 KB HTML. 83,503 chars of Wiki debug notes are rendered into the page inside a closed `<details>`. 39 rows with no windowing. |
| 3 | Responsive | 1 | Table has `min-width: 900px` inside a 356 px box. Actions column is off screen. Row text overlaps. 25,910 px phone page. |
| 4 | Theming | 4 | All colours come from tokens, with a dark set for kind colours. Only `rgba(0,0,0,.18)` in a map shadow, not on this page. |
| 5 | Anti-patterns | 2 | `detect.mjs` found 4 items (below); the real issues are overlapped text and clipped actions rather than AI tells. |
| **Total** | | **11/20** | Acceptable, significant work needed. |

Detector (`node detect.mjs --json page.html findings.py`): `overused-font` (Geist; **false positive**, it is a mandated token in SPEC), `single-font` (**false positive**, three families are loaded and used), `em-dash-overuse` (142 in body; **true but out of page scope**, it is the 83 KB notes block and titles like "Findings — perf-coach"), `numbered-section-markers` (**false positive**, it is commit shas/dates in the notes).

## Measurements

- Container: `.findings-page` is **716 px wide** at 1440 (`.inner > *:not(.table-wrap) { max-width: 72ch }`, `site/style.css:58`; mock main is 1280 px max, 1200 px content). The sidebar takes 272 px; the table gets 716 of 1168 px.
- Table: `.finding-head` has `min-width: 900px` and columns `150 / 1fr / 170 / 100 / 260` + 3 x 16 gap + 40 padding = 1fr resolves to **116 px**. Scroll width 900 vs client width 714 at 1440 and 356 at 390.
- Confirm button x=985..1065, the table right edge is 1027: **Confirm is cut off, Dismiss (x=1073) is fully hidden** at 1440 without horizontal scrolling. At 390 they sit at x=689 and x=777 (viewport 390).
- Title column: the `<b>` title is 178 px wide in a 116 px column: **overflows by 62 px and prints over the Feature column** (title right edge 677 vs feature left 631 at 1440).
- Heights of first rows at 1440: 192, 422, 422, 422, 445, 399 px; total of 39 rows 15,340 px. At 390: 704, 682, 726 ...; total 24,600 px.
- Targets: chips 40 px (SPEC min 40), Confirm/Dismiss 40 x 80 (SPEC: 44 for primary controls), `<select>` 40 px, row inline links (`Show 7 more`, `Compare`, `Open <file>`) **18 px high**, shell brand 40 px, sidebar buttons 36 px, search input 21 px inner.
- Contrast from real tokens (WCAG): muted on white 6.66, muted on paper 6.11, kind-doc 5.90, kind-bug 5.71, kind-contradiction 6.51, link 6.68, accent on white 5.14, accent on tint-2 4.81, accent on paper 4.71, ink on white 12.89, ok on ok-bg 5.65. Dark: muted 5.97, kind-doc 6.40. All pass 4.5. `--soft` (#9a9aa4) is 2.79 on white but is not used on this page.
- Page console: 1 error, `ReferenceError: doc is not defined`.
- Headings: two `<h1>`: "Findings" and (inside Wiki debug notes) "Findings — perf-coach".
- Fonts in use: Geist, Instrument Serif, Geist Mono, plus an `Arial` fallback (form controls: `<select>`/`<button>` do not inherit `font-family`).
- JS off: all 39 rows render and are expanded, chips are inert but visible (6 chips that do nothing), Confirm/Dismiss are real POST forms, but the actions are clipped (I2).

## Issues, ranked

### P0

**P0-1. Findings JS crashes on the first row; Confirm/Dismiss lose the no-reload promise.**
- Where: `site/assets/lookout.js:515` uses `doc.createElement`; `doc` is declared only in the first IIFE (L6), not in the findings IIFE (L466). Also L518 `f.target = "finding-sink"`.
- Evidence: console `ReferenceError: doc is not defined`. After load only **1 of 39** rows has `is-collapsed`; `iframe[name=finding-sink]` is absent; `apply()` never runs at the end (L535). Expand/collapse listeners are attached only to row 1 (L507). Clicking Confirm falls back to a full POST and a 303 redirect, which reloads a 16,017 px page at the top.
- Impact: SPEC says "Actions save without a page reload". The triage loop (the whole point of the page) is broken.
- Fix: `document.createElement` (or `var doc = document;`). Then re-check counts/Showing text.
- Command: **harden**. Scope: shared file `site/assets/lookout.js`, findings block only (page-only logic).
- Shots: `shots/desktop-1440-top.png` (rows 2+ expanded), `shots/nojs-1440.png`.

**P0-2. Actions column is unreachable and the Finding/Feature text overlaps at 1440.**
- Where: `.finding-head` (`site/assets/lookout.css:170`) `grid-template-columns: 150px minmax(0,1fr) 170px 100px 260px; min-width: 900px` inside `.findings-page` forced to 716 px by `.inner > * { max-width: 72ch }` (`site/style.css:58`, same rule in `render_site.py:1196`).
- Evidence: `1fr` resolves to 116 px; the title `<b>` measures 178 px and prints over the Feature cell (62 px overlap); Confirm is cut at x=1027, Dismiss at x=1073 is hidden; the table needs a horizontal scroll that is not signposted. Mock: container 1280 px, columns `150 / 1fr / 190 / 110 / 220`, Confirm and Dismiss visible.
- Impact: Confirm and Dismiss are the primary actions of the page; the user must discover a horizontal scrollbar inside a card to use them. P0 for phone use (see P1-1).
- Fix: let `.findings-page` use the content width (override the 72ch cap for this page, as `.table-wrap` is already exempt), use the mock columns, drop `min-width: 900px` in favour of a stacked layout under about 900 px.
- Command: **adapt** (layout) then **normalize**. Scope: page-only CSS in `lookout.css` plus one container rule in the shared shell (`render_site.py` ~L1196 and `site/style.css:58`).
- Shots: `shots/desktop-1440-top.png`.

### P1

**P1-1. Phone (390 px): the table is a 900 px strip in a 356 px window; actions are at x=689.**
- Where: same CSS as P0-2.
- Evidence: `tableScroll [900, 356]`, Confirm at x=689 and Dismiss at x=777 on a 390 px viewport; the visible columns are Kind, a 116 px title that wraps every 2-3 words, and a sliver of Feature. Rows 637-726 px tall. Page height 25,910 px. The sidebar (feature tree, "151 suggested features" box) pushes the page title down to y=634 (one and a half screens before the h1).
- Impact: this tool is used on a phone; triage is impossible there.
- Fix: below ~720 px render each row as a card (kind badge + title/detail, feature · since line, then full-width Confirm / Dismiss at 44 px). Collapse the sidebar into a toggle or move it after content.
- Command: **adapt**. Scope: page CSS (rows) plus shared shell (sidebar order on mobile).
- Shots: `shots/phone-390-top.png`, `shots/phone-390.png`.

**P1-2. Row expand control is not keyboard- or screen-reader-accessible.**
- Where: `findings.py:356` `<div class="finding-head" data-finding-toggle>`; `lookout.js:507` click on a `div`; `lookout.css:181` `cursor: pointer`.
- Evidence: no `role`, `tabindex`, `aria-expanded`, or button. The only way to see the 3 biggest commits and Open/Compare links is a mouse click on the row (with JS), and nothing indicates the row is clickable.
- Impact: Sam (keyboard) cannot open the evidence needed to decide Confirm vs Dismiss. Mock shows the detail visible for the first row.
- Fix: a real `<button aria-expanded>` (e.g. on the title or a caret), `aria-controls` the `.finding-more` panel; add a visible caret.
- Command: **harden**. Scope: page (`findings.py` `_row`, `lookout.js` block, `lookout.css`).

**P1-3. Filter chips and row state expose no state to assistive tech or to the no-JS reader.**
- Where: `findings.py:371-376` chips are `<button type="button">` with only a CSS class for active; `lookout.js:489-500`.
- Evidence: `aria-pressed` is `null` on all 6 chips; the status group and the kind group are visually one row with a `chip-sep` span that is not `aria-hidden`; with JS off the 6 chips are visible but do nothing.
- Fix: `aria-pressed` toggled with the class; wrap in two `role="group"` with labels; hide the chip row when there is no JS (`.js` class or `[hidden]` removed by script) so there are no dead controls.
- Command: **harden**. Scope: page.

**P1-4. Row status badge and the "new" wording leak into the table; Action cell is overloaded.**
- Where: `findings.py:360-361`: `<span class="badge badge-new" data-status-badge>new</span>` in the Action column next to the buttons.
- Evidence: every one of the 39 rows shows a grey "new" pill (`badge-new` has no rule beyond `.badge`), and the filter calls the same state "To triage". The mock has only Confirm / Dismiss in this cell. The pill also eats 40 px of the 260 px column and is what pushes Confirm out of view.
- Fix: show a status badge only when the row is Confirmed (green, existing `.badge-confirmed`) or Dismissed; no badge for to-triage.
- Command: **distill** (or **clarify** for the copy). Scope: page.

**P1-5. Row detail is hidden-by-default for 38 rows only because of the crash, and the mock is expanded by design for the focus row.**
- Evidence: see P0-1. After P0-1 is fixed every row will be collapsed with no visual hint (`finding-more` is `display: none`), so the "3 biggest commits" evidence in SPEC is hidden by default.
- Fix: keep the first row (or the focused row) expanded and add a visible expander; no-JS keeps all expanded.
- Command: **clarify**. Scope: page.

### P2

**P2-1. 16,017 px / 25,910 px page with 39 rows and no grouping or pagination.**
- Evidence: row heights 192-445 px at 1440 (due to the 116 px title column), 83 KB of notes HTML after the table, `Showing 39 of 39` only at the bottom (y=15,810).
- Impact: counts are at the top, the Export action is 16,000 px away. After P0-2 rows shrink to about 80 px; still consider a sticky summary and moving "Export confirmed as bulk-create file" next to the counts when `confirmed > 0`.
- Command: **distill** + **layout**. Scope: page.

**P2-2. Kind badge differs from the mock.**
- Where: `lookout.css:101` `.kind { border-radius: 6px; font-family: var(--font-label); font-size: 12px; padding: 2px 10px }`.
- Evidence: mock: `border-radius: 999px; padding: 4px 10px; font-size: 13px; font-weight: 500`, Geist (not mono). Colours match tokens (contrast 5.7-6.5).
- Command: **normalize**. Scope: shared component (`lookout.css` `.kind`), check other pages that use `.kind` (`rg "class=\"kind"` before changing).

**P2-3. Titles for "Code contradicts doc" are not plain language.**
- Where: `findings.py:160` `f'{c["doc"]["file"]} says something the code does not do'`.
- Evidence: both live rows read "backend/services/race_finish_estimate.py says something the code does not do" with the real point only in the detail line. Mock: "Docstring and code disagree on which estimate wins". 20 of 39 titles are longer than 60 characters (max 76), and 116-commit rows show a file path as the title.
- Fix: this is generator copy, not data: lead with the claim (`c["claim"]`, truncated) and move the path to the detail. (No new data needed.)
- Command: **clarify**. Scope: page (`findings.py`). Note: touches only render strings, not the vault.

**P2-4. Feature cell is plain text; Since is ISO and sometimes empty.**
- Where: `findings.py:359`.
- Evidence: mock shows the feature as a link (to Trace) and "24 Nov"; live shows `plan-matching` as text, `2026-08-05`, and 2 rows with an empty Since (the contradiction rows). An empty cell is not "no data" language.
- Fix: link the feature to its wiki or trace page when the page exists (`project_urls.py`); format the date short; show "unknown" or an em dash only when truly missing.
- Command: **clarify** / **normalize**. Scope: page.

**P2-5. Touch targets under the SPEC floor.**
- Evidence: Confirm / Dismiss 40 px (SPEC: 44 for primary controls; `.btn` is 44, overridden at `lookout.css:178`); inline links in the expanded panel 18 px high (`Show 7 more` 83x18, `Compare` 58x18); on phone each is in a 16 px gap.
- Command: **adapt**. Scope: page CSS (`.finding-actions .btn`, `.finding-links a`).

**P2-6. Error handling is a blocking `alert` naming a server script.**
- Where: `lookout.js:526`.
- Fix: inline message in the row ("Could not save. Try again."), keep the buttons enabled; no mention of `serve_site.py`.
- Command: **clarify** / **harden**. Scope: page.

**P2-7. Duplicate `<h1>` and 83 KB of notes inside the page.**
- Where: `findings.py:397` embeds `notes_html` from `trace_view.render_findings_html`, which emits `<h1>Findings — perf-coach</h1>`.
- Evidence: two h1 elements; `notesText = 83,503` characters; `<details>` closed at y=15,854.
- Fix: demote the inner heading to h2 and shorten or link out; consider a separate page. (Content is existing data, so only the heading level and placement.)
- Command: **harden** (heading) / **optimize** (size). Scope: shared (`trace_view.py`), check its other callers first.

### P3

**P3-1. Footer stamp shows a placeholder dash.** `render_site.py` footer prints `develop · — · 2026-08-19` (page.html L115); the sha is missing. SPEC says `branch · short sha · built date time`, and placeholders are not copy. Command: **clarify**. Scope: shared shell (`render_shell_footer`).

**P3-2. Form controls fall back to Arial.** `<select>` (`lookout.css:168`) and `<button>` do not set `font-family`; `measure.py` finds `Arial` in use. Mock: `font: 14px Geist`. Command: **typeset**. Scope: page + `.btn` shared.

**P3-3. Focus indication is the browser default** (`outline: auto 1px rgb(0,95,204)`), thin on the dark Confirm button and on chips. No `:focus-visible` rule anywhere in `lookout.css`. Command: **harden**. Scope: shared (`lookout.css`).

**P3-4. Mock deviations in spacing.** Page title is 40 px (`.page-title`), mock 44 px; mock `h1` has the subtitle at 16 px; the breadcrumb "findings" above the title is not in the mock; counts cards are `.card` with 10 px/16 px padding (match). Command: **polish**/**typeset**. Scope: shared `.page-title`.

**P3-5. No-JS: 6 dead filter chips.** See P1-3.

## What works

- The data model is right for the job: stable ids, review file, deterministic order, plain intro sentence (matches mock copy exactly).
- Token use is clean and the contrast numbers all clear 4.5:1, light and dark.
- No-JS fallback is real: every row is expanded and Confirm/Dismiss are POST forms.
- Filters (status, 3 kinds, feature) and counts use the mock's words.

## Differences from the mock (`Findings.dc.html`)

1. Layout width: mock main is 1280 px max with the table full width; live table is 716 px (72ch cap) beside a 272 px sidebar. The mock page has no sidebar; SPEC allows one "on pages that have one", so keep it but do not let it squeeze the table.
2. Column widths: mock `150 / 1fr / 190 / 110 / 220`; live `150 / 1fr / 170 / 100 / 260` with `min-width: 900`.
3. Actions: mock shows Confirm (ink) and Dismiss (outline) fully visible, 40 px; live clips Confirm and hides Dismiss; live adds a grey "new" badge in the cell.
4. Kind badge: mock pill 999 px, Geist 13/500; live 6 px radius, Geist Mono 12.
5. Feature column: mock link; live plain text.
6. Since column: mock "24 Nov" in mono 13; live ISO date `2026-08-05` in mono 12, blank on 2 rows.
7. Finding titles: mock plain sentences ("The data_version check never runs"); live file paths and "says something the code does not do".
8. Detail line: mock includes inline "Open line · Verify snippet" and "Show commits" links in the line; live puts links in the expanded panel and the verify snippet in a `<pre>` (4 of them).
9. Expanded row: mock first row open, panel indented 186 px under the title with heading "Biggest changes since the doc was edited", sha links, "Show N more", "Open README.md", "Compare doc vs code"; live: no heading, bullet list, links "Open <path> · Compare", rows collapsed (and broken, P0-1).
10. Row background: mock expanded row `#fbfbfc`; live none.
11. Footer line: mock "Showing 5 of [N]." (placeholder), "Confirmed findings can be sent to Commander as a fix sprint." and a link "Export confirmed as bulk-create file →"; live "Showing 39 of 39." and a secondary **button** with no explanatory sentence.
12. Page title: mock 44 px serif, no crumb; live 40 px with a "findings" crumb above.
13. Filter row: mock all in one row with the feature select on the right; live wraps "Code contradicts doc" to a second line at 1440 because the container is narrow.
14. Extra on live, not in the mock: the 83 KB "Wiki debug notes" details block, a second `<h1>`, the sidebar with "151 suggested features" box.
15. Phone: the mock does not show a 390 px layout; SPEC requires 44 px primary targets and the page must be usable there.

## Suggested order for Phase 2

1. harden: fix `doc` crash (P0-1), a11y of expander and chips (P1-2, P1-3).
2. adapt: container width, columns, phone card layout (P0-2, P1-1, P2-5).
3. normalize / clarify: kind pill, status badge, feature link, date, titles, footer sentence (P1-4, P2-2..P2-4, P3-1).
4. distill / optimize: notes block and duplicate h1 (P2-7), page length (P2-1).
5. polish at the end.
