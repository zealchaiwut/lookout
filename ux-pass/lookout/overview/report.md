# Overview (project home): Phase 1 diagnosis

Page: `/perf-coach/index.html` (generator `project_home.py` `render_body` + inline `CSS` L563+; shell and layout in `render_site.py` L1160-1295 and L1535-1800; behaviour `site/assets/lookout.js`). Mock: `docs/design/ui-v2/Main.dc.html`, rules in `SPEC.md` row "Main".
Nothing was changed except files under `ux-pass/lookout/overview/`. Browser steps were headless only (no live overlay).

Evidence files in `ux-pass/lookout/overview/`:
- `shots/live-1440.png`, `shots/live-390.png` (JS on)
- `shots/nojs-1440.png`, `shots/nojs-390.png` (JS off)
- `page.html` (saved served HTML, 29 KB, 175 anchors, 148 of them in the sidebar)

## Scores

### Critique: 26 / 40 (Acceptable, upper end)

| # | Heuristic | Score | Key issue |
|---|---|---|---|
| 1 | Visibility of system status | 3 | Data sources lists read / missing with a red square or green dot. Footer stamp shows `develop · — · 2026-08-19`: the sha is an empty dash. |
| 2 | Match system / real world | 2 | "missing" / "read" are the only state words. Source labels "Brief", "Spec pack", "Code index" are unexplained. "Third-party service called over HTTP" appears as a runtime chip. |
| 3 | User control and freedom | 3 | Project switcher, section nav and Resync are always visible. No way back to a project list other than the switcher. |
| 4 | Consistency and standards | 3 | Cards are the same family as the other pages but ignore the white card surface the mock uses. Labels differ from the mock: "Open system diagram" is the only link on that strip. |
| 5 | Error prevention | 3 | Read-only page, nothing destructive. |
| 6 | Recognition rather than recall | 3 | Start here has no counts beyond the sentence. The "Check 1 wiki page" card does not say which page, so you must open it to know. |
| 7 | Flexibility and efficiency | 3 | Cmd+K / `/` focuses search (`lookout.js:233`). Sidebar tabs. No keyboard hints shown. |
| 8 | Aesthetic and minimalist design | 2 | On a phone the sidebar (368 px) and the header (221 px) push the title to y=662, so the first screen has no project content. "perf-coach" is printed three times above the description (crumb, label, h1). |
| 9 | Error recovery | 2 | A missing source shows cause plus fix text, but the fix is plain text with no link or button ("Run Resync to collect it"), unlike the mock's "Create it" / "See run log" links. |
| 10 | Help and documentation | 2 | Cause and fix copy exists per source. Nothing explains what "Start here" ordering means. |
| **Total** | | **26** | Acceptable |

Cognitive load checklist: 3 failures out of 8 (moderate): visual hierarchy (flat, every card is the same grey on grey), minimal choices (148 sidebar links plus 8 nav items plus 5 projects around a content area with about 10 actions), progressive disclosure (the 119-item atlas tree is not on screen but the feature tree and the Start here list compete on a phone).

### Audit: 14 / 20 (Good)

| # | Dimension | Score | Key finding |
|---|---|---|---|
| 1 | Accessibility | 3 | 17 of 25 sub-44 px targets are in the content area (see P1-3). Contrast passes everywhere measured, one weak spot (P2-5). No visible focus style for page links beyond browser default (only `.card:focus-visible` is defined). |
| 2 | Performance | 3 | Page is 29 KB, no images on this project. Fonts load from Google Fonts render-blocking CSS in `<head>`. 148 sidebar anchors are repeated on every page. |
| 3 | Responsive | 2 | No horizontal scroll (scrollWidth 390 = viewport, though `html, body {overflow-x:hidden}` at `render_site.py:1531` would mask any). The runs strip does not read as a flow at 390 px (stray arrows). Sidebar stacks above content. |
| 4 | Theming | 3 | Tokens used almost everywhere, dark mode defined (`lookout.css:37`). Exceptions: `#2e9e5b` hard-coded dot (`project_home.py:588`), `var(--ink-2)` is used 8 times but is not defined anywhere. |
| 5 | Anti-patterns | 3 | No gradient text, glass, hero metrics or nested cards. The page is plain, with no serif display type that the mock has. |
| **Total** | | **14** | Good |

Detector (`detect.mjs --json` on `page.html`): 2 findings, both false positives for this product: "overused font Geist" (Geist is the SPEC font) and "single font" (the detector only sees Geist Mono in the page; Instrument Serif is present for the shell brand only, so the real finding is P1-1 below: the h1 should use it). `project_home.py` is Python and is not scannable by the detector.

Contrast, computed from the real tokens (light theme, page bg `#f5f5f5`):

| Pair | Ratio | Result |
|---|---|---|
| ink `#2d3142` on paper | 11.82 | pass |
| muted `#4f5d75` on paper | 6.11 | pass |
| accent `#bf4520` links on paper | 4.71 | pass AA text (barely) |
| accent on white | 5.14 | pass |
| `.ph-source` ink at opacity .8 | 6.48 | pass |
| green dot `#2e9e5b` on paper | 3.13 | pass for a 3:1 graphic, but it is the only signal besides the word "read" |
| soft `#9a9aa4` on paper | 2.56 | not used on this page |
| dark theme: accent 7.34, muted 6.5, dot 5.29 | | pass |

## Issues, ranked

### P0
None. Every action on the page is reachable and the content is complete without JavaScript (`shots/nojs-1440.png`, `shots/nojs-390.png` match the JS-on shots except the sidebar, which shows as a plain open `<details>` list, see P2-3).

### P1

**P1-1. Hierarchy is flat: the title and Start here carry no more weight than body text.**
- Where: `project_home.py:566-575` (`.ph-label`, no rule for h1), shared `render_site.py:1201` `h1 { font-size: 1.6rem }`.
- Evidence: h1 is 25.6 px bold Geist (`--font-title` Instrument Serif is not applied; the mock is 52 px serif regular). Start here h2 is 17.92 px and cards are 15 px text with a 12 px number. Mock: numerals at 34 px serif, title 16 px bold plus a 14 px muted description line under it.
- Command: `typeset` (h1, numerals), then `bolder` only if hierarchy is still weak.
- Scope: h1 rule is shared (`render_site.py`, affects every page); numerals and description are page-only (`project_home.py` CSS, `render_start_here`).
- Shots: `shots/live-1440.png` top 100-620 px.

**P1-2. Cards and chips are the same colour as the page (no surface).**
- Where: `project_home.py:571,574,579,583` use `background: var(--paper)`; the page background is also `--paper`.
- Evidence: computed bg of `.ph-chip`, `.ph-card a`, `.ph-feat` is `rgb(245,245,245)`, equal to body `rgb(245,245,245)`. The mock uses `#ffffff` (`--paper-2`) for chips, cards, runtime boxes and feature cards, which is what makes them read as objects.
- Command: `normalize` (swap to the existing `--paper-2` token).
- Scope: page-only (`project_home.py` CSS).
- Shots: `shots/live-1440.png` cards at y=500-1470.

**P1-3. Touch targets and tap spacing are far below 44 px on the main actions.**
- Measured at 390 px (same at 1440): "Wiki" 25×17, "Trace" 32×17, "Review suggestions →" 133×17, commit sha link 54×17, "Situation" 61×19, "Open system diagram" 150×19, sidebar tab buttons 117×36 (mock 36 px min is fine), `<summary>` rows 20 px high, shell project links 145×39, search input 21 px high inside a 40 px field. Wiki and Trace sit 8 px apart.
- Evidence: 25 elements below 44 px in either dimension; 10 of them are in the content column.
- Command: `adapt`.
- Scope: feature-card links page-only (`.ph-feat a`, `project_home.py:594`); sidebar `summary` and tabs are shared (`render_site.py:1787-1793`); shell links shared (`render_site.py:1535+`).
- Shots: `shots/live-390.png` y=1790-2530.

**P1-4. On a phone the sidebar and header put the page content 662 px down (first screen has no project info).**
- Where: `render_site.py:1286-1293` (`@media (max-width:720px)` makes the sidebar `position: static`, full height block above `main`). Header wraps to 221 px.
- Evidence: measured h1 y=662 of a 3058 px page; the sidebar (368 px) holds a tab bar, a 3-row tree and the dashed box, all before the title. The mock's aside also wraps above `main` on a narrow screen (`flex: 1 1 260px`), so stacking is in the mock too; the real page adds a 221 px header (brand + project switcher, 2 rows of nav, search row) on top of it. I did not render the mock at 390 px, so the comparison of the two phone layouts is from its CSS only.
- Command: `adapt` (put main first or collapse the sidebar in a `<details>` on small screens; reduce header rows).
- Scope: shared (`render_site.py` layout and shell CSS), affects all project pages.
- Shots: `shots/live-390.png` y=0-660.

**P1-5. Data sources hide the fix: text instead of an action link, and "missing" is the only word.**
- Where: `project_home.py:472-485` `render_data_sources`; fix copy comes from `_SRC_FIX`.
- Evidence: 3 of 6 rows say "missing" with a cause and a plain-text fix ("Run Resync to collect it."). The mock gives every row a one-line cause, names what was not read, and puts an inline link ("Create it", "See run log"). Mock also puts the section in a white card, two columns beside Recent changes.
- Command: `clarify` (copy and links using the data already available: Resync is a link `../resync.html` and a slide-over).
- Scope: page-only (`project_home.py`).
- Shots: `shots/live-1440.png` y=1510-1840.

### P2

**P2-1. `--ink-2` is not defined, so the "muted" rules do nothing.**
- Where: `project_home.py:566,569,576,577,580,581,590,593` use `var(--ink-2, var(--ink))`; `grep ink-2` finds no definition in `site/assets/lookout.css` or `render_site.py`.
- Evidence: `.ph-label`, `.ph-num`, `.ph-cause`, `.ph-hidden` render in ink `#2d3142` (computed) where the mock uses muted `#4f5d75`, so secondary text has the same colour as primary. `.ph-source` and `.ph-hidden` fall back to `opacity:.8` as a dim.
- Command: `normalize` (use the existing `--muted` token).
- Scope: page-only.
- Shots: `shots/live-1440.png` y=100-140, 560-620.

**P2-2. "How it runs" strip reads badly when it wraps, and shows arrows in the wrong places.**
- Evidence: at 1440 the 4 boxes wrap after the third, leaving a trailing arrow after Database (x=975) and Background jobs alone on a second row. At 390 each box is its own row with a right-pointing arrow beside it (x=264, 199, 205) that points at nothing. The mock's last arrow is `←` (the worker polls the queue) and boxes are `flex: 1 1 180px` so four fit in one row. Here `max-width: 240px` and `ph-rt` content makes widths 240/175/181/205, no equal columns.
- Command: `layout`-type fix through `normalize` / `adapt` (equal flex-basis, hide arrows at small widths).
- Scope: page-only (`project_home.py:578-581`, `render_how_it_runs`).
- Shots: `shots/live-1440.png` y=690-870, `shots/live-390.png` y=1330-1680.

**P2-3. Feature cards: the summary repeats the title on 3 of 5 cards, and cards have unequal link sets.**
- Evidence: "Activity sync and reconcile", "Week board", "Coach week import" show the title again as the description (`_feature_summary` falls back to `label`, `project_home.py:309-314`). Race finish estimate shows a 3-line, 40-word sentence while the mock keeps one short line. Only 2 of 5 have a Wiki link and none has a Diagram link, so "Wiki · Diagram · Trace" (SPEC) shows partial sets. The grid is `minmax(240px,1fr)` (mock 300 px).
- Command: `distill` (hide the repeated line; clamp long ones) and `clarify`.
- Scope: page-only (`project_home.py`). The missing Diagram link is a data condition (`"```mermaid" in page`), no change to data.
- Shots: `shots/live-1440.png` y=980-1470.

**P2-4. Start here: second card cannot be understood without opening it, and the numbered cards lack description lines.**
- Evidence: "Check 1 wiki page with unverified steps or open questions" (60 chars) at 390 wraps to two lines and does not name the page; `Triage N findings` never shows because `drift.md` has 0 `## Flag` headings, so the list has 2 actions instead of the mock's 4 in a 2×2 grid. At 1440 each card is a full-width single row (716×49) instead of a two-column grid of 16 px padded cards.
- Command: `clarify` and `normalize`.
- Scope: page-only (`project_home.py:185-196, 573-577`).
- Shots: `shots/live-1440.png` y=450-620.

**P2-5. Sidebar and shell: duplicated brand, tab buttons without colour, hidden sidebar tabs with JS off.**
- Evidence: "lookout" brand appears twice, in the top bar (`.shell-brand`, Instrument Serif 26 px) and at the top of the sidebar (`.sidebar .brand`, mono); the mock has it once. Sidebar tab buttons (`render_site.py:1789`) set no `color`, so "By screen" and "By code" compute `rgb(0,0,0)` instead of muted `#4f5d75`. Their tray is `--accent-tint` (`#fbeee8`, pink) where the mock uses neutral `#f0f1f4`. With JS off (`nojs-1440.png`) the tabs are replaced by three nested `<details>` ("By area" open, "By screen", "By code"), the dashed review box is inside the first one and "By screen" and "By code" appear below it, which reads as disorder but is complete.
- Command: `normalize`, `quieter`.
- Scope: shared (`render_site.py:1164-1200, 1787-1793`).
- Shots: `shots/live-1440.png` x<272, `shots/nojs-1440.png` x<272.

**P2-6. Recent changes section is absent, so the page has one section fewer than the spec and the empty line is easy to miss.**
- Evidence: `vault/projects/perf-coach/history.json` does not exist (checked), so `render_recent_changes` returns "". The line "Nothing to show for: Recent changes." (13 px, y=1835) is as specified in SPEC, but it sits at the bottom after Data sources; in the mock it follows the two-column grid and gets a top rule.
- Command: `quieter` (give the line the mock's muted style and rule).
- Scope: page-only.
- Shots: `shots/live-1440.png` y=1830.

### P3

**P3-1. Footer stamp shows `develop · — · 2026-08-19`.** The sha is a dash because it is not collected for this build; the mock shows `develop · 4af9811951e6 · built 2026-12-07 12:29` (branch · sha · built date time). Command: `clarify`. Shared (`render_site.py:1609`, stamp builder). Shot: `shots/live-1440.png` bottom right.

**P3-2. Content is capped at 72ch (716 px) so 1440 px has 340 px of empty right margin.** `render_site.py:1196` `.inner > *:not(.table-wrap) { max-width: 72ch }`. The mock main column goes to 1180 px and puts Recent changes and Data sources side by side. Command: `layout` through `adapt`. Shared rule, affects every page.

**P3-3. Hard-coded green `#2e9e5b` for the OK dot** (`project_home.py:588`) is not a token and is not the mock's `#2f7d4f`; the theme already has `--ok` (`#1f6b3d`, dark `#7fd1a0`). Contrast of the dot on paper is 3.13 (graphic minimum is 3). Command: `normalize`. Page-only.

**P3-4. `Situation — the latest state of this project.` line** sits between chips and Start here but is not in the mock; the mock has "From PRODUCT.md · edit description". Command: `distill`. Page-only (`project_home.py:541`).

**P3-5. Focus visibility.** Only `.card:focus-visible` is defined (`render_site.py:1277`); links, summaries and buttons rely on browser defaults, and `.shell` search input has `outline: none` (`render_site.py:1573`). Command: `harden`. Shared.

**P3-6. Google Fonts are render-blocking in `<head>`** (page.html:7-9), and Geist is requested at 400 and 600 only while headings use 700 (computed h1 weight 700 is synthesised). Command: `optimize`/`typeset`. Shared (shell head).

## Differences from the mock

Measured at 1440 against `Main.dc.html`:

1. Title: real h1 is 25.6 px bold sans; mock is 52 px Instrument Serif regular.
2. Header block: real has a mono crumb "perf-coach" plus the "PROJECT · ZEALCHAIWUT/PERF-COACH" label (title repeated three times); mock has only the label.
3. Description link: mock "From PRODUCT.md · edit description"; real "From PRODUCT.md" only, plus an extra "Situation — the latest state of this project." line not in the mock.
4. Chips: real are grey on grey (same as page); mock are white with `#c9cdd6` border. Chip content is real data (Render, Neon, Mac Mini, a fourth "Third-party service called over HTTP" chip).
5. Start here: real is an unframed list of full-width rows with a 12 px number; mock is a white 12 px-radius panel with title, subtitle "What Lookout needs from you...", a 2-column grid of cards, 34 px serif numerals, bold title and a description line per card. Real has 2 cards (findings and sources actions are not generated: 0 flags, `_missing_sources` returned 0), mock has 4.
6. Start here accent card: real uses a 3 px inset left bar; mock uses a full 1.5 px accent border and an accent numeral.
7. How it runs: real has no right-aligned "Open system diagram →" in the heading row (link is below, left); real boxes lack the mono uppercase kind label above the bold title (mock "BROWSER / Frontend pages"); real box widths are unequal, they wrap to 2 rows, the 2nd box has no highlighted border (mock: Render box has a 1.5 px ink border), arrows are not inverted for the worker (mock `←`).
8. Main features: real grid min 240 px (2 columns) with 3 of 5 cards repeating the title as description; mock min 300 px with a one-line description each and Wiki · Diagram · Trace link row on every card (real has Wiki on 2 cards, Trace on 5, Diagram on none).
9. Recent changes: absent in real (no events), listed in the muted line; mock shows 5 rows with date, title and PR refs, and a "Full history by sprint →" link.
10. Data sources: real is a full-width list in the main flow, mock is a white card at the right of Recent changes (2-column grid); real rows say "missing" / "read" with no link, mock gives each row a sentence plus an inline action link and only lists red squares for problems; mock green is `#2f7d4f`, real `#2e9e5b`.
11. Hidden-sections line: real "Nothing to show for: Recent changes." at the bottom, no divider; mock has it inside the Data sources card under a top rule.
12. Sidebar: real has a second "lookout" brand header, a pink tab tray (`#fbeee8`), black inactive tab text, and a collapsed 3-group tree (calculations / integrations / plan) with a disclosure triangle; mock has a neutral `#f0f1f4` tray, `#4f5d75` inactive text, an always-open list of areas with leaf links, and the active leaf highlighted. Real aside has no white background surface (mock `#fff`) and no vertical full-height rule.
13. Layout width: real content is 716 px wide, mock main goes to 1180 px with 40 px padding.
14. Footer: real shows `develop · — · 2026-08-19` under a full-width top rule and the body ends 1995 px; mock `develop · 4af9811951e6 · built 2026-12-07 12:29`.
15. Phone (390 px): the real page puts the title 662 px down below the header and the full sidebar; mock stacks the aside first too, but without a 3-row header, so the real header is the larger offset; runs strip is a column with orphan arrows; targets for links are 17-19 px high.

Items in the mock that are placeholders, not copy (per SPEC): "Triage [N] findings", "[UAT url]". They should show real counts or stay hidden, which the real page already does (no findings card).
