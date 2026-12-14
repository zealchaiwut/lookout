# Feature wiki: Phase 1 diagnosis (read only)

Page: `/perf-coach/wiki/race-finish-estimate.html`. Mock: `docs/design/ui-v2/Wiki.dc.html`. SPEC row "Wiki" in `docs/design/ui-v2/SPEC.md`.
Source: `wiki_page.py` (markup in `render_page` L374-469, `_nav` L332, `_step_card` L229, `CSS` L471-532), shell and layout CSS in `render_site.py` (`.inner` L1195-1196, `h1`/`h2` L1201-1206, `.sidebar` L1165, `.shell-*` L1538+), `site/assets/lookout.css` (tokens only, no wiki rules).
No code was changed. Files written: this report, `page.html`, `index.html` (saved served html), `shots/`. Detector output is summarised in the Audit section.

Screenshots (`ux-pass/lookout/wiki/shots/`):
- `wiki-1440.png` (1440x8817), `wiki-1440-nojs.png` (identical height 8817: no content depends on JS)
- `wiki-390.png` (424x13172; the PNG is 424 wide while the viewport is 390, see issue 3), `wiki-390-nojs.png`
- Crops used: `wiki-1440-part0..2.png`, `wiki-390-part0..2.png`

## Scores

### Critique (Nielsen), 24/40, Acceptable

| # | Heuristic | Score | Key issue |
|---|---|---|---|
| 1 | Visibility of system status | 3 | Verified / Docs disagree badge on each step, active feature and nav-current marked. Footer stamp shows `develop · — · 2026-08-19` (sha is `—`). |
| 2 | Match system / real world | 2 | Step cards print raw formulas and `Reads TSS series.` as the plain-words line; settings "What it changes" is a templated `Tunes the calculation in step 13: ...`; "Open questions" text is a generator message ("Step ... dropped: constant 1000 not found"). |
| 3 | User control and freedom | 3 | Anchors and `:target` highlight work, details/summary answer form can be closed. No way back to the top from 8,800 px of page. |
| 4 | Consistency and standards | 2 | Title is Geist 700 where every other title and the mock use Instrument Serif; step numbers fall back to generic `serif`; links are accent orange (mock: blue `#2e5aa8`). |
| 5 | Error prevention | 3 | Answer form is a no-JS `<form>` with `required`; nothing destructive. |
| 6 | Recognition rather than recall | 2 | Left rail is 15 sibling features plus 6 anchors, the page body starts at y=1134 on desktop (see issue 1). 13 of the 15 siblings are dead text (`.nav-off`) with no explanation. |
| 7 | Flexibility and efficiency | 2 | No jump-to-step, no collapse for 18 steps, 16 settings and a 45-column schema dump; no back-to-top. |
| 8 | Aesthetic and minimalist design | 2 | 18 identical step cards, 17 of them "Verified" (17 identical green pills = noise, the one exception is lost). API section dumps full column lists (about 90 lines). |
| 9 | Error recovery | 2 | Empty states are one grey sentence ("No screen shows this feature directly.", "No history recorded for this feature yet.") with no cause or next step. Mock: reason plus fix. |
| 10 | Help and documentation | 2 | One-line intro under "How it is calculated" is good. Nothing explains "Docs disagree", "Runs on render", or why a sibling is not a link. |
| **Total** | | **24/40** | Acceptable |

Cognitive load checklist (8 items): fails single focus (the left rail competes with the content), chunking (15 siblings in one group, 18 steps), minimal choices (9 live nav links plus 13 dead labels on a decision point), progressive disclosure (API/schema fully expanded), visual hierarchy at the top (title is below the fold). 5 failures: high load.

Personas: Alex (operator re-entering a project): has to scroll 1,134 px to read the title; no keys. Casey (phone): 13,172 px page, step code links cut off at the right edge, settings table scrolls sideways and its Name column breaks mid-word. Sam (a11y): two `<main>` elements, tap targets 17-22 px, no visible focus style on wiki links (browser default only).

### Audit, 11/20, Acceptable

| # | Dimension | Score | Key finding |
|---|---|---|---|
| 1 | Accessibility | 2 | Nested `<main>` (2 in the document, `wiki_page.py:469` inside `render_site.py` `<main class="content">`); 4 `nav` landmarks; 46 of 65 links/controls in the content area are under 24 px high; step number is a link with no label. Contrast itself passes (below). |
| 2 | Performance | 3 | Static HTML, 51 KB, one script, no images (the screenshot slot is empty). Page is 8,817 px (desktop), 13,172 px (phone) of DOM; the schema dump is the heavy part. Fonts load from Google with only 2 Geist weights (400, 600) while the CSS asks for 500 and 700 (synthesised weights). |
| 3 | Responsive | 1 | At 390: 67 elements extend past the viewport (`a.step-code` right edge up to 424), document is 424 wide, so the page scrolls sideways. Settings table is 604 px in a 356 px wrapper. Wiki rail stacks above content and pushes the title to y=1622. |
| 4 | Theming | 3 | Tokens used for most things; hard-coded `#bf4520`, `#e6f2ea`, `#1f6b3d`, `#fbeee8`, `#a63a19` in `wiki_page.py:497-512,529` although `--accent`, `--ok-bg`, `--ok`, `--kind-bug-bg`, `--kind-bug` exist in `lookout.css:12-23`. `--serif` is not defined (`wiki_page.py:503`), `--font-title` is. |
| 5 | Anti-patterns | 2 | `detect.mjs` (4 findings): overused-font (Geist, warning), single-font (warning), em-dash-overuse (20 em dashes in body, warning), numbered-section-markers (advisory). The numbered steps are the real feature (an ordered calculation) so that one is a false positive; the em dashes are mostly generated `file — path:line` separators; the "single font" finding is a detector artefact (Geist is in the stylesheet; the title just does not use the display face). Real tell: uniform card grid of 18 identical cards. |
| **Total** | | **11/20** | Acceptable |

Contrast, computed from the real tokens (WCAG):
- ink `#2d3142` on paper `#f5f5f5`: 11.82. muted `#4f5d75` on paper: 6.11, on white: 6.66.
- accent link `#bf4520` on paper `#f5f5f5`: 4.71 (passes, barely); on white 5.14; accent on `#fbeee8` tint: 4.53 (barely).
- Verified `#1f6b3d` on `#e6f2ea`: 5.65. Docs disagree `#a63a19` on `#fbeee8`: 5.71.
- `.nav-current` is `var(--bg)` on `var(--text)`: `#f5f5f5` on `#2d3142`, 11.82 (mock: white).
- `--soft #9a9aa4` on paper is 2.56 and fails, but it is not used on this page.
No contrast failure on this page.

Measured target sizes (desktop; phone is the same except on-this-page, 9 of 9 under 44):
- Shell: 17 controls, 7 under 44 px; search input is 21 px tall inside its pill.
- Left feature sidebar: 8 controls, all under 44, 4 under 24 (`summary` 20 px, "Review suggestions" 17 px).
- On-this-page rail: 9 links, 34 px high, 8 under 44 (the current one wraps to 2+ lines for long names).
- Content: 65 controls, 46 under 44 and 46 under 24 (step code links 17-19 px, Map / Diagram / Trace 22 px high and 28-54 px wide, "Answer and record decision" summary 23 px).
- Mock asks 44 px for primary controls and 40 px for chips; none of the Map / Diagram / Trace links, step links or the Answer control comes close.

Font sizes in the content area (character count by size): 12px 2166, 12.25 273, 12.5 51, 11.8125 140 (the `.step-formula`/`code` at `.875em` of 13.5), 13 778, 13.125 915, 13.3333 15, 13.5 116, 14 3227, 15 2084, 16 239, 18 212, 22 87, 30 27, 40 20. That is 15 distinct sizes, several only 0.1-0.25 px apart (code `.875em` against inherited sizes). Minimum is 11.8 px.

## Issues, ranked

### P0

None. Every section renders with JavaScript off (`wiki-1440-nojs.png` has the same height and content), the answer form works as a plain POST, and no horizontal scroll at 1440.

### P1

**1. The page is laid out in the wrong order: left rail, then header, instead of two columns.** (`render_site.py:1196` `.inner > *:not(.table-wrap) { max-width: 72ch }` applied to `.wiki-layout`.)
Evidence: `.wiki-layout` measures 716 px wide at 1440 (the `.inner` is 1088). The rail takes 200-220 px and `.wiki-main` has `flex: 999 1 600px`, so 28 + 220 + 600 > 716 and the flex row wraps. Result: the 980 px tall rail sits on its own row, `h1` starts at y=1160 (mock: under the top bar, about y=140), and the right 372 px of the content column is empty. At 390 the title is at y=1622 (after the whole rail and the 368 px feature sidebar).
Fix: let `.wiki-layout` opt out of the 72ch cap (`.inner > .wiki-layout { max-width: none }`), keep the rail as a left column, then only on phones collapse the 15 siblings behind a details or a horizontal scroller.
Command: **adapt** (with **normalize** for the mock layout). Page-only for the wrap (the cap rule is in the shared `render_site.py` shell CSS, `.inner > *`, so the fix should be scoped to `.wiki-layout`; the wiki CSS in `wiki_page.py` is the right place).
Shots: `shots/wiki-1440-part0.png`, `shots/wiki-390-part0.png`.

**2. Two navigation systems stacked on the left, and the page-level rail is mostly dead text.** (`wiki_page.py:332-350` `_nav`, shared sidebar `render_site.py:1765+`.)
Evidence: the app sidebar (By area / By screen / By code, 272 px) already lists the same features, and the wiki rail repeats the 15 sibling features. 13 of the 15 are `<span class="nav-off">` (no page yet) in muted grey that looks the same as links except for 4 of them in ink. 2 are real links (`plan-matching`, `training-load`) plus the current one. Mock has 2 siblings (Race finish estimate, Race calibration) and 6 anchors.
Fix: show siblings that have a wiki page as links, put the ones without a page behind "N more without a wiki yet" (no new data: counts already computed in `_nav`), keep the 6 anchors.
Command: **distill** then **clarify** (label dead items "no wiki yet"). Page-only (`wiki_page.py`).
Shot: `shots/wiki-1440-part0.png` (rail, y 150-840).

**3. Phone: page scrolls sideways and code links are cut off.** (`wiki_page.py:497-512` `.step-card`, `.step-meta`, `.settings-table`.)
Evidence: measured at 390: `scrollWidth` 424; 67 elements extend past 390, led by `a.step-code` (right edge 408-424, 18 of 18 step links). The long mono path (`backend/services/race_finish_estimate.py:56`) has no wrap rule. The settings table is 604 px wide in a 356 px wrapper and the Name column wraps `TAPER_M / AX_FORM / _FACTOR` mid-word on desktop already (the Name cell is about 90 px wide, see `shots/wiki-1440-crop-settings.png`).
Fix: `overflow-wrap: anywhere` on `.step-meta`/`.step-code`; settings table: widen Name column (`white-space: nowrap` or `min-width`) and on phone render each row as a stacked block.
Command: **adapt**, **harden**. Page-only.
Shots: `shots/wiki-390-part2.png` (code links cut at the right edge), `shots/wiki-1440.png`.

**4. Title and step numbers do not use the display face; the page does not look like the mock.** (`wiki_page.py:482`, `:503`; `render_site.py:1201`.)
Evidence: `h1.wiki-title` computes to Geist 700 40 px (mock: Instrument Serif 400 48/1.05). `.step-num` uses `var(--serif, serif)`, and `--serif` is not defined anywhere, so it renders in the browser's generic serif (Times) instead of `--font-title`. `.page-title` (`lookout.css:75`) already defines the right look.
Fix: `h1` use `var(--font-title)` 400 48px; `.step-num` `var(--font-title)`.
Command: **typeset**. Page-only for the two rules in `wiki_page.py`; `lookout.css .page-title` could be reused (shared).
Shot: `shots/wiki-1440-part0.png` (bottom), `shots/wiki-1440-part1.png`.

**5. Nested `<main>` landmark.** (`wiki_page.py:469` `<main class="wiki-main">` inside `render_site.py` `<main class="content">`.)
Evidence: 2 `main` elements in the document (`page.html` lines 21 and 24). Screen readers get two main landmarks; skip-to-main lands on the outer one.
Fix: use `<div class="wiki-main">` (or `<article>`).
Command: **harden**. Page-only.

**6. Content-area targets are far under 44 px.** (`wiki_page.py:471-532`.)
Evidence: 46 of 65 content controls under 44, all 46 also under 24 px high (see measurements above): `Map / Diagram / Trace` 22 px, `.step-code` links 17-19 px, `Answer and record decision` 23 px (mock: 40 px high button), `Open the finding` links inline text. On phone the on-this-page links are 34 px (9 of 9 under 44).
Fix: `.wiki-links a`, `.step-meta a`, `.q-answer summary` get `min-height: 40-44px; display: inline-flex; align-items: center`; make `Answer and record decision` the dark button of the mock.
Command: **adapt**. Page-only (shell controls are shared, see issue 11).
Shots: `shots/wiki-1440-part0.png`, `wiki-390-part0.png`.

### P2

**7. All links are accent orange; the mock uses blue links and keeps the accent for attention (max 2 per view).** (`render_site.py:1208` `a { color: var(--accent) }`.)
Evidence: 45 of the 71 content links compute to `rgb(191, 69, 32)`. In the page, the orange step-code path links, Map/Diagram/Trace, "See finding", "Open the finding" and the settings paths all share the accent with the one real attention item (the 18th step, "Docs disagree"). The attention card therefore does not stand out. SPEC tokens: link `#2e5aa8` (contrast 6.13 on paper).
Fix: `a { color: var(--link) }` in the content; leave accent for `.step-bad`, the open question and the project switcher.
Command: **colorize** (and **quieter**). Shared: `render_site.py:1208`, so it changes every page; do it as `.wiki-main a` here and propose the global change to the orchestrator.
Shot: `shots/wiki-1440-part1.png`, `wiki-1440-nojs.png`.

**8. 17 identical "Verified" cards bury the one that matters.** (`wiki_page.py:229-242`, `.step-card`.)
Evidence: 18 `li.step-card`, 17 plain and 1 `.step-bad` (step 18, y=4492, 3,000 px below the heading, `shots/wiki-1440-crop-settings.png`, top). Each card is about 137-180 px tall (about 3,100 px section on desktop; 4,659 on phone). Cards use `--bg` as background, same colour as the page (`rgb(245,245,245)`), mock uses white surface. A reader scanning for the "Docs disagree" card finds it only by scrolling to the end.
Fix: white surface cards; put the disagreement count in the section lead (for example under the h2: "1 of 18 steps disagree with the docs") and in the on-this-page entry; collapse formula text to one line with a details, or tighten a verified card to a single row. Counts are data already in the page.
Command: **distill**, **bolder** on the single flagged step (already has 1.5 px accent border; the number goes accent). Page-only.
Shot: `shots/wiki-1440-part1.png`.

**9. API and data section is a raw dump.** (`wiki_page.py:454` `api_sec`.)
Evidence: the SPEC Wiki row lists Settings and History but no schema list; the mock has an "API and data" link target but no content shown. On the live page: a 3-row endpoint table (handlers shown as `get_brief_today — backend/main.py:19678`), a one-line "Main function result fields" with 7 inline codes, 6 `h3` model headings (e.g. `economy_ceiling_snapshots (EconomyCeilingSnapshot) — backend/models.py:1579`), each followed by long column lists (`user_preferences` about 45 column names), plus "Unavailable reasons" with 6 bullets. Roughly 2,300 px. h3 uses the global `h3 { margin: 1.4rem 0 .4rem }`, the `Unavailable reasons` and `Schema` headings are `h3` right after `h2` with no separation.
Fix: wrap each model's column list in `<details>` (names stay in the DOM without JS), show the first 8 columns; keep endpoint table.
Command: **distill**. Page-only.
Shot: `shots/wiki-1440.png` (y 5700-7600), `shots/wiki-1440-crop-end.png` (top).

**10. Empty states say what is missing but not why or what to do.** (`wiki_page.py:158,456` and `screen-card`.)
Evidence: "Where it shows · no screen / No screen shows this feature directly." in a 380x100 white box; "No history recorded for this feature yet." Mock shows the screenshot card ("Where it shows · Performance · 7 Dec") and four sprint rows. SPEC and Main/Screens boards use "cause and fix in plain words" for absent data.
Fix: say the cause ("no screen in the capture config links to this feature") and the next step ("Screens: see which screens exist" with a link), same for history ("Decisions you record below land here").
Command: **clarify**. Page-only (`wiki_page.py`), copy only, no new data.
Shot: `shots/wiki-1440-part0.png` bottom, `shots/wiki-1440-crop-end.png` (History).

**11. Shell issues seen on this page (shared).** (`render_site.py` shell and sidebar.)
- Footer stamp reads `develop · — · 2026-08-19` (sha is an em dash); mock: `develop · 4af9811951e6 · built 2026-12-07 12:29`. Shot `shots/wiki-1440-crop-end.png` (bottom right).
- Left feature sidebar is 272 px wide and sticky at 100vh on desktop; it consumes 19% of the width on a page that has its own rail. Not in the Wiki board (the board has only one rail).
- Search input is 21 px tall within a 44 px pill; target is the input only.
- Phone: nav wraps to two rows and the search placeholder is cut ("Search features, APIs, file"), the 368 px sidebar sits above the content.
Command: **adapt** / **normalize**. Shared: `render_site.py` (`render_shell_header`, `.sidebar`, `.shell-*`, footer stamp).
Shots: `shots/wiki-390-part0.png`, `wiki-1440-part0.png`.

### P3

**12. Hard-coded colours that exist as tokens.** `wiki_page.py:497 (#bf4520), 509-512 (#e6f2ea #1f6b3d #fbeee8 #a63a19), 529 (#bf4520)`; use `--accent`, `--ok-bg`, `--ok`, `--kind-bug-bg`, `--kind-bug`. Command: **normalize**. Page-only.

**13. Detector: 20 em dashes in body copy.** Most come from generated `X — path:line` strings (`wiki_page.py`, API and Unavailable reasons) and chips such as `Open questions · 1`. Replace with `·` or a colon. Command: **clarify**. Page-only.

**14. Type scale has 15 sizes in 12-22 px.** `.875em` code inside 13-15 px parents gives 11.8 and 13.1 px; settle on 12 / 14 / 16 / 18 / 22 / 48 and give `code` a fixed px size. Command: **typeset**. Shared for `render_site.py:1213 code { font-size: .875em }`, page-only for wiki rules.

**15. Settings "What it changes" is templated.** `wiki_page.py:253-257` ("Used in step 6: ...", "Tunes the calculation in step 13: Load calibration history", fallback "Tuning value defined in X"). Reads as filler on 16 rows (3 distinct phrasings). Shorten to "Step 13" with the step title as a link to `#step-13`. Command: **clarify**, **distill**. Page-only. No data change.

**16. Step number is a link with no accessible name beyond the digit; `:target` background is only `--accent-tint`.** `wiki_page.py:235`. Add `aria-label="Step 4"` / `Link to step 4`. Command: **harden**. Page-only.

**17. Fonts.** The Google link requests Geist 400/600 only (`render_site.py:1134` area), but the CSS uses 500 (nav-current, badges, labels) and 700 (headings): the browser synthesises both. Command: **typeset** (shared, one string in `render_site.py`).

**18. No back-to-top / no sticky anchor strip on an 8,800 px (desktop), 13,100 px (phone) page.** The rail is `position: sticky` on desktop (`wiki_page.py:475`), but it is 980 px tall, taller than the 900 px viewport, so the six section links are below the fold of the sticky box and unreachable when scrolled. Command: **adapt**. Page-only.

## What works (keep)

- Content parity with the mock structure: header (kind, title, summary, chips, Map / Diagram / Trace), How it is calculated with numbered step cards and badge, Settings table, History, Open question box with dashed accent border and an inline answer form, Known issues.
- The flagged step already has the 1.5 px accent border, accent number and "Docs disagree" pill; badge colours pass contrast (5.65 and 5.71).
- No-JS: identical page without JavaScript, answer form is a real POST.
- Section landmarks use `aria-labelledby`; headings: 1 h1, 6 h2 in order.
- No images, 51 KB HTML, no horizontal overflow at 1440.

## Differences from the mock (Wiki.dc.html)

1. Layout: mock is two columns (rail 200-220 px left, content right) from y about 100; page wraps so rail is above the content and the title starts at y=1160 (issue 1).
2. Rail: mock lists 2 siblings plus 6 anchors; page has 15 siblings (13 are dead text) plus 6 anchors; the app sidebar adds a second left column (issue 2). Rail label is "Racing" in the mock and "calculations" on the page (area name from data, OK).
3. Anchor labels: "How it's calculated" (mock) vs "How it is calculated" (page); counts "Known issues · 3" vs "· 6" (data).
4. Breadcrumb `projects / perf-coach / wiki / race-finish-estimate` is not in the mock.
5. Kind label: mock `Feature · confirmed · Racing` (area title-case); page `FEATURE · CONFIRMED · CALCULATIONS` (fine, data).
6. Title: mock Instrument Serif 48/1.05 weight 400; page Geist 700 40/1.05 (issue 4).
7. Summary paragraph: 18/1.5 in both, but the mock constrains width to the column; page text width 716 px, no problem.
8. Chips: mock white pills with `#c9cdd6` border, 13 px; page chips use `--bg` (transparent on paper) with `--border #d9dce3` border and 12 px text (`.chip` font-size 12px overrides the 13px parent). Chip text: mock "Render · Python", page "Runs on render" (data).
9. Links: mock blue `#2e5aa8`, page orange accent (issue 7).
10. Screenshot slot: mock shows a card with a screenshot "Where it shows · Performance · 7 Dec"; page shows "Where it shows · no screen" and a text box (data absent, issue 10).
11. Step cards: mock white `#fff` surface, plain-words line, code link, no formula block; page cards are paper-coloured, and add a `Reads ...` line and a mono formula block on a white strip, 18 steps (data) (issue 8). Step number serif face is wrong (issue 4).
12. Step badge: mock `Verified` / `Docs disagree` as in the page (match). Step 4 in the mock has "See finding" link after the code link, page has it too (match).
13. Settings table: mock columns Name / Value / What it changes / Where with names in one line; page names break mid-word (`TAPER_M AX_FORM`) and the value column shows real values (data) (issue 3).
14. History and decisions: mock has 4 sprint rows with replaces chip and struck-through superseded entry; page says "No history recorded for this feature yet." (data), and the Decision / replaces / superseded styles (`.chip-replaces`, `.h-row.superseded`) could not be seen in the shot because no rows exist.
15. Open question: mock is a card with heading "Open question", one question, a dark 40 px "Answer and record decision" button and an "Open the finding" link; page heading is "Open questions" (plural), the question is a bullet list and "Answer and record decision" is an orange `<summary>` text with a triangle, no button, no finding link (issue 6).
16. Known issues: mock lists `Known issues · 3` as an anchor but shows no section; page shows 6 issue rows with a `kind-tag` mono label (acceptable; extra over the mock).
17. API and data: anchor exists in the mock but no section is drawn; page has the full schema dump (issue 9).
18. Footer: mock `develop · 4af9811951e6 · built 2026-12-07 12:29`; page `develop · — · 2026-08-19` (issue 11).
19. Shell: mock has no left feature sidebar on the wiki board; the page adds the 272 px "By area / By screen / By code" sidebar with the "151 suggested features" dashed box (SPEC says the sidebar is "on pages that have one", so only a question for the orchestrator whether wiki should have it).
20. Phone (mock has no phone board): page overflows to 424 px, rail precedes title (issues 1, 3).
