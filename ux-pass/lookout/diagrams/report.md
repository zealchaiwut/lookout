# Diagram index: phase 1 diagnosis

Page: `/perf-coach/diagrams/index.html` (generator `diagrams_index.py`, filter JS `site/assets/lookout.js:328-345`, shell and base CSS in `render_site.py`, tokens `site/assets/lookout.css`).
Mock: `docs/design/ui-v2/Diagrams.dc.html`, SPEC row "Diagrams". Register: product.
No code was changed. Only files written: this report, `shots/`, `measure.py`, `measure2.py` (read-only Playwright probes).

Screenshots (`ux-pass/lookout/diagrams/shots/`): `diagrams-1440.png`, `diagrams-390.png`, `diagrams-1440-nojs.png`, `diagrams-390-nojs.png`, saved HTML `index.html`.
Detector (`detect.mjs --json` on the saved html): 3 hits, all low value. Geist "overused font" (it is the mock's font, so a false positive here), "single font" (false positive, Instrument Serif and Geist Mono are declared but the title does not use the serif, see P1-2), "numbered markers" (advisory, line 0; I found no 01/02/03 section markers on the page, so I treat it as a false positive). `diagrams_index.py` scans clean. Contrast was computed from the real tokens (WCAG formula).

## Scores

### Critique: 24 / 40 (Acceptable)

| # | Heuristic | Score | Key issue |
|---|---|---|---|
| 1 | Visibility of system status | 2 | 4 of 9 cards say "not built" but the page never says so in one place; the filter chips do not expose their pressed state; Build diagram gives no pending or result state on this page |
| 2 | Match system / real world | 2 | "makes no API calls the code index could resolve" is jargon and is repeated three times; the real cause (see P1-4) is hidden |
| 3 | User control and freedom | 3 | Filters reversible, All chip resets. No empty-filter message |
| 4 | Consistency and standards | 2 | Cards are the same colour as the page, unlike the card style on other pages; `button.chip` is 35 px, spec says 40 |
| 5 | Error prevention | 3 | Build is a POST form, not a link; no confirm needed (stage only) |
| 6 | Recognition over recall | 3 | Kind label on every card, counts on chips |
| 7 | Flexibility and efficiency | 2 | No keyboard shortcut; the chips filter but the URL does not record it; `#card-id` deep link works |
| 8 | Aesthetic and minimalist | 2 | 4 identical dashed-accent boxes with 110 px of blank grey above them; half the grid is empty at 1440 |
| 9 | Error recovery | 2 | A missing card gives a reason and a Build button but not what to do when Build cannot fix it |
| 10 | Help and documentation | 3 | Lead sentence is fine; the mock's "opening a missing diagram" explainer and run-log command are not shown |
| | **Total** | **24 / 40** | |

Personas: Alex (operator, wants the one diagram): 9 cards, no search, all thumbnails unlabeled shapes, so he must read titles. Casey (phone): the first card starts at y = 902 on a 900 px screen, so nothing is visible without scrolling past the shell (P0-1). Sam (keyboard): chips announce no state, focus ring is the browser default.

### Audit: 13 / 20 (Acceptable)

| # | Dimension | Score | Key finding |
|---|---|---|---|
| 1 | Accessibility | 2 | Filter chips are toggle buttons with no `aria-pressed`; filtered-out cards leave no announcement; focus ring is browser default blue (rgb 0,95,204) |
| 2 | Performance | 3 | 36 KB html, 5 inline SVG thumbnails, `loading=lazy` on shots; nothing heavy |
| 3 | Responsive | 2 | No horizontal overflow (scrollWidth 390), but the shell plus sidebar push content 634 px down on a phone; chips and Build are 35 px high |
| 4 | Theming | 3 | Tokens used throughout; two hardcoded fallbacks (`#666`, `#bf4520`) in the page CSS; `--bg`, `--text`, `--border` aliases instead of the semantic names |
| 5 | Anti-patterns | 3 | No gradient, glass or hero metrics. Tell: four identical dashed boxes, empty thumbnails |
| | **Total** | **13 / 20** | |

## Issues, ranked

### P0

None. Every card is reachable and the filter works with and without JavaScript (all cards show with JS off, chips are inert but harmless).

### P1

**P1-1. Phone: the content starts below the fold.** Measured at 390 px: header 221 px, sidebar 368 px, `h1` at y = 634, first card at y = 902, total page 3336 px. The sidebar (By area tree plus the 151-suggestions box) sits above the content.
- Where: `aside.sidebar` and `header.shell`, `render_site.py` ~L1286 and ~L1619 (`@media (max-width: 720px)`).
- Command: `adapt` (collapse the sidebar behind a toggle or move it below the content on phones; wrap the nav in one scrolling row).
- Shared: yes, `render_site.py` shell CSS. Not page-only; fix once for every page.
- Shot: `shots/diagrams-390.png`.

**P1-2. Cards have no surface.** `.dx-card` uses `background: var(--bg)`, which is `--paper` (#f5f5f5), the same as the page. The mock uses white cards (`--paper-2`). The border (#d9dce3 on #f5f5f5) is 1.26:1, so the cards are barely separated from the page and the thumbnail band is invisible.
- Where: `diagrams_index.py:26-27` (`background: var(--bg)`).
- Command: `normalize` (use `--paper-2` like `.card` in `lookout.css:76`).
- Page-only (one line in the page CSS).
- Shot: `shots/diagrams-1440.png`.

**P1-3. The page title is not in the mock's face or size.** `h1` computes to Geist 700, 25.6 px. The mock uses Instrument Serif 400 at 44 px, and `lookout.css:75` already defines `.page-title` (Instrument Serif, 40 px) for this. A small crumb (`diagrams`) sits above it in monospace, which the mock does not have.
- Where: `diagrams_index.py` body string, `<h1>Diagrams</h1>`; `render_site.py:1201`.
- Command: `typeset`.
- Shared: `.page-title` exists in `lookout.css`; the h1 style in `render_site.py:1201` is shared. Page-only fix is to use `class="page-title"`.
- Shot: `shots/diagrams-1440.png`.

**P1-4. Three screen cards say the same unhelpful reason and the real cause is hidden.** All of Log, Plan and Performance read "…makes no API calls the code index could resolve." The mock gives a specific cause ("calls an API the code index could not resolve") and a run-log link. In `_reason()` the 'bad' branch is only taken when `api_calls` has an unresolved call; on this vault the scripts have no resolved calls, so the generic line is shown for all three. Also the Log card says "training-log.js, training.js makes" (plural subject, singular verb).
- Where: `diagrams_index.py:_reason` (L83-95).
- Command: `clarify` (plain wording, grammar, say what to do next; do not invent data, keep the existing fallback sentence).
- Page-only.
- Shot: `shots/diagrams-1440.png`.

**P1-5. Missing cards waste the thumbnail band.** The 110 px band above each of the 4 missing cards is empty grey, and the reason is pushed below it. In the mock the reason and the Build button sit inside the tinted 150 px band, and the band is the card's signal. Here the card height is 276 px against 207 px for built cards, and a third of the screen grid is blank.
- Where: `diagrams_index.py:_card` (`thumb = ""` when missing; `.dx-thumb`, L29-30).
- Command: `distill` / `normalize` (move the reason and button into the band, accent tint `--accent-tint-2`).
- Page-only.
- Shot: `shots/diagrams-1440.png`.

### P2

**P2-1. Filter chips lack state semantics and are 35 px high.** `button.chip` renders 35 px (spec: 40 px for chips; `.chip` in `lookout.css:83` sets `min-height: 28px` after `.chip, .filter-chip` sets 40, so the later rule wins). The active chip is only the `.on` class: no `aria-pressed`, the `.on` rule is page CSS. `.filter-chip` and `.filter-chip--active` already exist in `lookout.css:78-84` and give the right height and look. Without JS the chips are dead buttons.
- Where: `diagrams_index.py:28` and the `chip_html` string; `lookout.js:330-343`; `lookout.css:78-84`.
- Command: `normalize` (use `.filter-chip` / `--active`), `harden` (aria-pressed, hide or label the chips with no JS, announce the count).
- Shared: `lookout.css` `.chip` vs `.filter-chip` ordering; JS is page-specific.
- Shot: `shots/diagrams-1440.png`.

**P2-2. The Build diagram button is 35 px and styled as a chip, not the secondary button.** The mock has a 40 px, accent-bordered, accent-text button. `.btn-secondary` (44 px) is in `lookout.css:86-92`. The button is disabled without a server (`data-needs-server`) with no explanation.
- Where: `diagrams_index.py:_card` form string.
- Command: `normalize`, `clarify` (say why it is off when static).
- Shared: `.btn` exists. Page-only change.
- Shot: `shots/diagrams-1440.png`.

**P2-3. Content column is capped at 72 ch, leaving the right 370 px of the screen empty.** At 1440 the content width is 1088 px but `.inner > * { max-width: 72ch }` (`render_site.py:1196`) makes the grids 716 px wide, so there are 2 columns where the mock has 3 (340 px min) for screens and 4+ (240 px) for features. Grid min is 260 px (mock 340 for screen cards, 240 for the system grid).
- Where: `render_site.py:1196` and `diagrams_index.py:21`.
- Command: `adapt` / `normalize`.
- Shared: the 72ch rule is shared; the page needs an exception for its grids (page-only override acceptable).
- Shot: `shots/diagrams-1440.png`.

**P2-4. Screen section title comes from the file name.** "Training Log" is derived from `training-log.html` and does not match the mock's "Training screen". The `id` is `screen-frontend-pages-training-log-html-log`, long but only a hash target. Hash targeting works (3 px solid outline, tested), but the scroll lands at y = 619 with the sticky shell, not checked for overlap.
- Where: `diagrams_index.py` (`title = Path(name).stem...`).
- Command: `clarify`.
- Page-only.

**P2-5. System card is flagged "not built" and the only count shown is "Screens · 3".** The System chip count is hard-coded to 1 (`chips` list), so it says "System · 1" even when the card is missing, and "Screens · 3" counts three cards of which none has a diagram. The chips therefore overstate what exists.
- Where: `diagrams_index.py` (the `chips` list).
- Command: `clarify` (counts of built vs total, e.g. "Screens · 0 of 3"; keep the data as is).
- Page-only.

**P2-6. Focus ring is the browser default.** Measured: `outline: auto 1px`, colour rgb(0,95,204) on the chips, cards and Build button. The page uses `.card:focus-visible` in `render_site.py:1277` with the accent but `.dx-card` and `.chip` do not.
- Command: `normalize`.
- Shared candidate: add one `:focus-visible` rule for `.chip`, `.filter-chip`, `.btn` in `lookout.css`.

### P3

- **P3-1.** Card kind label (`dx-kind`, 11.2 px muted, 6.11:1 on paper, OK) is shown on screen cards too; the mock shows it only on System and Feature cards. Screen cards in the mock have no label. `quieter`, page-only.
- **P3-2.** The built-feature thumbnails are 60-90 px shapes in a 110 px band (mock 150 px, shapes with a focal accent box). Text is stripped, so every thumbnail looks like an unlabeled grey rectangle. `polish`, page-only.
- **P3-3.** The system card in the mock has a 1.5 px ink border to separate it from feature cards; here there is no distinction other than the label. `bolder`, page-only.
- **P3-4.** Hardcoded fallbacks `#666` and `#bf4520` in `diagrams_index.py:21,34-36` and the `--bg/--text/--border` aliases. `normalize`.
- **P3-5.** The footer stamp reads `develop · — · 2026-08-19` (no sha). The spec wants `branch · short sha · built date time`. Data from the build; shared (`render_shell_footer`), may be a data gap, do not invent.
- **P3-6.** Phone: the search placeholder is cut ("Search features, APIs, file", input 190 px wide). Shared shell, `adapt`.
- **P3-7.** Contrast check, all pass: ink on paper 11.82, muted on paper 6.11, accent on paper 4.71, link on paper 6.13. Dark mode: muted 6.5, accent 7.34. Fail only for `--soft` on paper (2.56), which this page does not use.

## What works
- All 9 cards are real links or real forms; no JavaScript is needed to see every section.
- `:target` highlights a card from a missing-diagram link (3 px accent outline), matching the "never a 404" rule.
- Nav targets are 44 px, no horizontal overflow at 390 px, no text under 11 px in the main area.

## Differences from the mock (Diagrams.dc.html)

1. Page title: Geist bold 25.6 px plus a mono crumb; mock is Instrument Serif 44 px, no crumb.
2. Lead: 15 px, copy lacks "; each box in a diagram links to its code."; mock is 16 px with that sentence.
3. Chips: 35 px high, no pressed state; mock 40 px. Active chip shows light text on ink as in the mock. Chip counts match the mock format (All · 9, System · 1, Screens · 3, Features · 5) only by coincidence of the data.
4. Layout: grids are 2 columns inside a 716 px column; mock uses a 1280 px main with 3 screen columns (min 340) and auto-fill 240 px feature cards.
5. Cards are paper-grey on paper-grey; mock cards are white.
6. Card thumbnail band 110 px; mock 150 px with #fafafa band and a bottom divider.
7. Screen cards: carry a "SCREEN" kind label; mock has none. Mock screen cards show a four-box strip with a focal accent box; here the built ones are scaled-down real diagrams, and the missing ones are blank.
8. Missing cards: reason and Build button are below an empty band; mock puts the reason and the button inside the tinted band. Reason text is generic; mock names the cause and links "see why in run log" (that link is absent here).
9. Build diagram: 35 px chip; mock 40 px accent-outline 600-weight button.
10. Screen section heading is "Training Log" (from the file name); mock "Training screen".
11. System card: rendered as a missing card; mock shows a built card with a 1.5 px ink border and "Browser, Render, Neon, Mac mini".
12. Feature cards: "6 nodes"; mock "11 nodes · overview + detail" and a placeholder note ("Node counts above are placeholders…, 151 suggested features get diagrams once you confirm them"). The 151 count appears only in the sidebar box here.
13. The "Opening a diagram that doesn't exist" panel with the `python screen_diagrams.py perf-coach --view Performance` command is not on the page.
14. Footer: `develop · — · 2026-08-19` right-aligned, as in the mock but with a dash in place of the sha.
15. Shell: a left sidebar (By area / By screen / By code) appears on this page; the mock board has no sidebar (SPEC lists it only for pages that have one). On phone it sits above the content (P1-1).
