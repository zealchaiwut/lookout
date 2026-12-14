# Feature review (features): Phase 1 diagnosis

Page: `/perf-coach/features/index.html` (311 KB, project perf-coach: 156 features, 7 areas, 151 to review). Mock: `docs/design/ui-v2/Features.dc.html`, rules in `SPEC.md` (Pages, Features row). Register: product.
No code changed. Evidence under this folder: `shots/features-1440.png`, `shots/features-390.png`, `shots/features-1440-nojs.png` (no JavaScript; 5 MB, 62,633 px tall), `measure.py` and `measure390.py` (the read-only probes behind the numbers below).

Sources: `features_page.py` (markup + the page's own `CSS` string, lines 443-498), `render_site.py` (shell and base CSS, e.g. L1196, L1201), `site/assets/lookout.css` (tokens, `.chip` L78-83, `.badge` L93-100), `site/assets/lookout.js` (L240-260 filters/selection, L263-325 actions and keys).

## Scores

### Critique: 24 / 40 (Acceptable: significant improvements needed)

| # | Heuristic | Score | Key issue |
|---|---|---|---|
| 1 | Visibility of system status | 3 | Progress bar and "5 of 156 reviewed" work; undo toast confirms actions. The permanent `serve_site.py` note is shown to everyone. |
| 2 | Match system / real world | 2 | Raw status word "candidate" in the detail title; "Logic wiki", "LLM names and groups", "Your docs / Code signals / You confirm" are unexplained. |
| 3 | User control and freedom | 3 | Undo toast (8 s), Next area, filters. No way to see the previous item except J/K, which is invisible. |
| 4 | Consistency and standards | 2 | Actions are native unstyled controls (Arial 13.3 px, 2 px black inset borders) beside rounded Geist chips; status badge in the list is mono, the detail one is a different style. |
| 5 | Error prevention | 3 | Dismiss is one click with no confirm but is undoable; Merge into is a free-text field that accepts a name that is not a feature (the page then silently does nothing, `lookout.js` returns on empty only). |
| 6 | Recognition rather than recall | 2 | Shortcuts C/M/R/D/J/K exist (lookout.js L311-323) and are not shown anywhere (mock shows them). Merge target list is hidden in a datalist. |
| 7 | Flexibility and efficiency | 3 | Keyboard accelerators and in-place save are good; undiscoverable and no filter for area, only Next area. |
| 8 | Aesthetic and minimalist design | 2 | Three stacked intro blocks (counts line, serve_site note, lead paragraph) plus a redundant `perf-coach` h2 push the queue to y=560 of a 900 px screen; the strip duplicates the sidebar and the progress line. |
| 9 | Error recovery | 2 | Failures show "Failed: <raw server text>" in the toast (lookout.js `run`, `say`). No inline field error. |
| 10 | Help and documentation | 2 | One lead sentence; nothing explains Merge into vs Rename, what Dismiss does to the vault, or the keys. |
| **Total** | | **24/40** | Acceptable |

### Audit: 12 / 20 (Acceptable: significant work needed)

| # | Dimension | Score | Key finding |
|---|---|---|---|
| 1 | Accessibility | 2 | Review actions are 21 px tall; filter chips are links with no pressed state; disabled tile contrast 2.48:1; progressbar has no name. |
| 2 | Performance | 2 | 156 `<article>` panels and 604 forms in one 311 KB document (hidden by CSS under JS); 62,633 px page without JS. |
| 3 | Responsive design | 2 | No overflow at 390 (scrollWidth 390) but 29 of 38 targets are under 44 px; the review panel sits 1,388 px down, below the whole sidebar. |
| 4 | Theming | 3 | Tokens used almost everywhere; hard-coded `#1f6b3d` / `#a63a19` and `#666` fallbacks in `CSS`. |
| 5 | Anti-patterns | 3 | No slop tells; the problem is unstyled defaults, not decoration. |
| **Total** | | **12/20** | Acceptable |

Detector (`detect.mjs --json` on the saved html): 3 findings, all judged noise. `overused-font` Geist (the mock itself specifies Geist, so not a defect). `single-font` (false positive: the mock pairs Instrument Serif titles, the page lost them, see P1-3). `em-dash-overuse` 21 (these are the vault data and `—` placeholders in the footer, not page copy; the page's own copy has none).

## Measured facts

- Layout at 1440: `main .inner` is 1168 px wide, but `.inner > *` is capped at 72ch = 716 px (`render_site.py:1196`). Inside it `.fp-cols` gives list 434 px and detail panel **258 px**. The mock gives list max 520 and panel 560+ in a 1360 px column. 412 px at the right of the page is empty.
- Touch targets, 38 interactive elements measured at 390: Confirm 63x21, Merge into (button) 79x21 / input 153x21, Rename 66x21, Dismiss 63x21, filter chips 88-122 x 35, "Next area" 83x23, "Review suggestions" 133x17, sidebar tree rows 366x20, By area/screen/code tabs 117x36, evidence links x20. Shell nav 44 high (ok). Target for mobile is 44 (mock buttons are 44, chips 40).
- Type: the h1 is 25.6 px Geist 600 (`render_site.py:1201`); mock is Instrument Serif 44 px. The selected feature title is 16 px in the detail panel (mock: Instrument Serif 34 px). Instrument Serif is loaded (`document.fonts.check` true) but unused on this page. 9 distinct size/family pairs inside `.fp` (12, 12.45, 12.8 mono, 13, 13.33 Arial, 15, 16, 17.92, 18). Arial 13.33 px appears on 4 controls: browser default, not a token.
- Contrast from tokens (light): ink `#2d3142` on paper 11.82; muted `#4f5d75` on paper 6.11, on white 6.66; badge `#a63a19` on paper 5.94 (on `--accent-tint` mock badge bg about 5.5); accent link `#bf4520` on paper 4.71 (passes AA by 0.2); link 6.13; `.tile.off` (opacity .45 over paper) 2.48:1 **fails**; `--soft` `#9a9aa4` 2.56 (not used here). Non-text: card/row borders `#d9dce3` on paper 1.26:1, `#c9cdd6` 1.46:1 (decorative borders, but the chips and inputs rely on them as the only edge; WCAG 1.4.11 wants 3:1 for control boundaries). Dark theme muted 6.5; the hard-coded badge colors are not themed.
- Counts: 156 rows, 156 details (1 visible with JS, 156 without), 604 forms, 7 areas, 5 chips; headings h1, h2 perf-coach, h3 Review queue, h3 per feature, h4 Evidence, h5 Found by / Linked to code.
- No JavaScript: content is all there (7 areas, 156 rows as anchors to `#d-…`, 156 stacked details), so the rule is met, but the page is 62,633 px tall and the filter chips are inert links to `#p-perf-coach`.
- Focus: no custom focus ring on `.rq-actions` controls or chips (default UA outline only; not verified visually, headless).

## Issues, ranked

### P1

**P1-1 Detail panel squeezed to 258 px, and the review layout does not use the screen**
- Where: `render_site.py:1196` (`.inner > *:not(.table-wrap){max-width:72ch}`) caps `section.fp`; `features_page.py:447` (`.fp-cols` `minmax(18rem,30rem) 1fr`).
- Evidence: list 434 px, panel 258 px, 412 px empty at the right (shots/features-1440.png). Actions wrap: "Merge into" button breaks to 2 lines, Confirm / Merge / Rename / Dismiss land on 4 rows; summary text wraps at 25 characters.
- Command: `adapt` (layout) with `normalize`.
- Scope: page + shared. The cap is a shared rule in `render_site.py` (all prose pages); this page needs an opt-out (e.g. `.fp` max-width none), the column widths are page-only (`features_page.py` CSS).
- Shot: shots/features-1440.png.

**P1-2 Review actions are unstyled native controls, 21 px high**
- Where: `features_page.py:228-235` markup, `:459-460` (`.rq-actions`, `.rv`), `:491` (`.rv button.primary`). No rule styles `.rq-actions button/input`.
- Evidence: Arial 13.33 px, 2 px black inset border, 0 radius, 21 px high (mock: 44 px high, 8 px radius, 15 px Geist 500/600, ink fill for Confirm, white with `#c9cdd6` border for the rest, Merge into as a labelled group). Dismiss and Confirm look like a different product from the chips and the shell. The 4 forms are `inline-flex` so Merge into / Rename wrap with their inputs unpredictably.
- Command: `normalize` (tokens, shared button vocabulary), `adapt` (44 px targets on phone).
- Scope: page-only CSS in `features_page.py`; check if a shared `.btn` already exists in `render_site.py`/`lookout.css` to reuse (the shell has Resync and tab buttons styled).
- Shot: shots/features-1440.png, shots/features-390.png.

**P1-3 Typography lost the title voice and the hierarchy is flat**
- Where: `render_site.py:1201` (`h1 { font-size:1.6rem }`), `features_page.py:405` (`<h2>perf-coach</h2>`), `:293` (h3 with status), `:292` kind line.
- Evidence: h1 25.6 px Geist; selected feature h3 16 px (same size as body); `perf-coach` h2 at 17.92 px and `Review queue` h3 at 18 px are as loud as the title; the primary object (feature name + summary) is the quietest text in the panel. Mock: Instrument Serif 44 px h1, 34 px feature title, mono caps kind line.
- Command: `typeset`.
- Scope: h1 rule is shared (`render_site.py:1201`; title font token `--font-title` already exists in `lookout.css:30`, so page-level override `.fp` is possible); feature title is page-only.
- Shot: shots/features-1440.png.

**P1-4 Raw word "candidate" and a leaking implementation note in the main flow**
- Where: `features_page.py:293` (`<span class="status candidate">candidate</span>` printed from the status value), `:437-439` (`fp-note`: "Review buttons work only while serve_site.py is running.").
- Evidence: detail title reads "Code State candidate" (list says "To review"); the note is shown permanently in muted text to someone who already has the server open and who is saving actions.
- Command: `clarify`.
- Scope: page-only. Status label mapping already exists in the list (`_row`); `lookout.js:276` maps labels for live updates but does not touch `.status` text (it sets `s.textContent=d.status`, so after a save the word becomes "confirmed" lowercase: same fix, JS side).
- Shot: shots/features-1440.png.

**P1-5 Keyboard shortcuts exist but are not shown**
- Where: `lookout.js:311-323` implements J/K/C/D/M/R; nothing in `features_page.py` shows them. Mock row: `C confirm · M merge · D dismiss · J/K next` in mono 13 px, right-aligned on the filter row. SPEC adds R rename.
- Evidence: 0 matches for "J/K" or "C confirm" in page text. Shortcuts that cannot be discovered do not serve the power user, which is the sole operator.
- Command: `clarify` (copy/hint); hide on phone (no keyboard).
- Scope: page-only.
- Shot: shots/features-1440.png.

**P1-6 Phone: the review panel starts 1,388 px down, under the whole sidebar**
- Where: shell layout (sidebar block before `main` on narrow, `render_site.py` ~L1619 `@media (max-width:720px)`), `features_page.py:498` (`@media 800px` single column).
- Evidence at 390: `section.fp` top at y=797, the detail panel at y=1,388 of a 1,985 px page; the user sees the sidebar tree (By area/screen/code tabs, 3 collapsed areas, dashed box) before any review task. After picking a row the panel is another screen away with no scroll or focus handoff. Targets: Confirm 63x21, Dismiss 63x21, tree rows 366x20, chips 35 high.
- Command: `adapt`, `harden` (scroll the panel into view on pick; sticky or bottom action bar within reach of the thumb).
- Scope: shared (sidebar order in `render_site.py`) and page (`features_page.py` CSS and `lookout.js` row pick).
- Shot: shots/features-390.png.

### P2

**P2-1 Filter chips: states and semantics**
- Where: `features_page.py:379-381` (`<a class="chip" href="#p-…">`), `lookout.css:78-83`, `features_page.py:468-470`.
- Evidence: filters are links, no `aria-pressed` / `aria-current`; "on" is color only (ink fill, fine, but not announced); 35 px high (mock 40 px, 14 px text; measured 12 px). Chip row mixes status filters (To review, Confirmed, Dismissed) with flag filters (Has a screen, Likely duplicates) without the mock's separator; `Has a screen · 0` and counts at 0 look like active options. The `.chip.on` text color is `--bg` `#f5f5f5` on ink (fine, 11:1).
- Command: `harden` (semantics), `normalize` (size/type).
- Scope: shared `.chip` in `lookout.css` and page CSS; class used by other pages' filter chips.
- Shot: shots/features-1440.png.

**P2-2 Counts strip is unexplained and competes with the progress line**
- Where: `features_page.py:397-402`, CSS `:444-446`.
- Evidence: "152 Your docs · 4 Code signals · 0 LLM names and groups · 5 You confirm" sits between lead and filters; these are source counts of the features, not actions, and not in the mock. At 390 it wraps into four 4-line boxes. "LLM names and groups: 0" is jargon.
- Command: `distill` (move into a collapsed "Where these came from" or drop from the main flow; keep the data).
- Scope: page-only.
- Shot: shots/features-1440.png, shots/features-390.png.

**P2-3 Intro stack pushes the queue below the fold**
- Where: `features_page.py:405` h2 `perf-coach` (repeats the project already in the top bar), `:437` counts line, `:439` note, `:370` lead, then progress, strip, chips, "Review queue 151" h3, then the list.
- Evidence: the queue header is at y=560 and the first row at y=665 (1440 view, 900 px viewport); the mock puts the lead + progress on one row (y≈180) and the filters directly after. "Review queue" restates the section.
- Command: `distill`, `adapt`.
- Scope: page-only (`features_page.py`).
- Shot: shots/features-1440.png.

**P2-4 Disabled "No Wiki / Diagram / Logic wiki / Trace / Map" tile fails contrast and reads as an error**
- Where: `features_page.py:266` (tile `off`), `:456` (`.tile.off{opacity:.45}`).
- Evidence: effective text `#9b9da4` on paper = 2.48:1 (needs 4.5). It lists internal names ("Logic wiki") and lacks the reason or next step; the mock's evidence block shows Entry point, Files, Found by instead.
- Command: `clarify` (copy: "Not linked to wiki, diagram or trace yet"), `colorize` (use `--muted` instead of opacity).
- Scope: page-only.
- Shot: shots/features-1440.png.

**P2-5 Merge target is a free-text field with a hidden list**
- Where: `features_page.py:228-230` (`<input list="merge-targets-…">`), datalist `:403-404`; mock uses a select "Merge into [Race finish estimate | Training load]".
- Evidence: the field is empty and unlabeled visually (only `aria-label`); the user must recall confirmed feature ids (5 now) and type them; typed text not in the list is posted. Placeholder / visible label absent.
- Command: `clarify`, `harden` (UI-level: visible label and a select if the data is the same confirmed list; no backend change). Needs care: a select changes the existing JS contract (`lookout.js:316-318` already auto-submits on `SELECT` change, i.e. the JS expects a select).
- Scope: page-only (`features_page.py`); JS already supports it.
- Shot: shots/features-1440.png.

**P2-6 No visible "Likely duplicates" hint in the selected panel for the current item, and the evidence is thin**
- Where: `features_page.py:286` (`.hint`, shows only when a hint exists), `:295-299` evidence.
- Evidence: panel shows only "Found by: docs" and "Linked to code"; mock shows Entry point, Files (mono links), Found by, hint box with accent tint `#fdf6f3` / border `#f3dcd2`. Page `.hint` uses a full `--accent` border (mock soft). The detail panel has no Entry point or Files lines; `_entry(f)` feeds the list row only (not shown for "Code State" because it has no entry point, so the data may simply be absent: check before asking for it).
- Command: `clarify`, `quieter` (hint border/tint).
- Scope: page-only.
- Shot: shots/features-1440.png.

**P2-7 Page weight: 156 detail articles and 604 forms in one document**
- Where: `features_page.py:392-395` (`details` built for every live feature), `_actions` per candidate.
- Evidence: 311 KB HTML; without JS the page is 62,633 px tall with 156 stacked panels; with JS 155 are `display:none`. Not measured in ms here (headless local); the cost is DOM size and a no-JS scroll of about 70 screens.
- Command: `optimize`.
- Scope: page-only but touches generation; must not change data. Options that stay in UI scope: limit hidden panels to the current area, or `content-visibility`. Flag to the orchestrator as a structural change, not a style fix.
- Shot: shots/features-1440-nojs.png.

### P3

**P3-1 Hard-coded colors and fallbacks**: `features_page.py:482` (`.badge.confirmed{color:#1f6b3d}`, `.badge.candidate{color:#a63a19}`), `#666` fallbacks at `:461,479,483,485,488,490`. Tokens `--ok`, `--kind-bug` and `--muted` exist (`lookout.css:15-20`) and are themed for dark. Also the row badge should use the shared `.badge-to-review/.badge-confirmed` (`lookout.css:97-98`) instead of a second badge vocabulary. Command: `normalize`. Page-only (uses shared tokens).

**P3-2 Selected row marker and sidebar**: row selection is ink-surface + 3 px accent bar (matches the mock), but the "Code State" row has no `aria-current` and the Suggestions list is not a labelled landmark (mock: `aria-label="Suggestions"` / `"Selected suggestion"`). Command: `harden`. Page-only.

**P3-3 Progressbar has no accessible name** (`features_page.py:374`; `role=progressbar` with only values). Add `aria-label="Features reviewed"`. Command: `harden`. Page-only.

**P3-4 Toast** (`features_page.py:489-490`, `lookout.js` `say`): fixed bottom center at 8 s with an Undo that is a bare 4 px-radius outline button without min-size (about 20 px); no safe-area inset on phone. Command: `adapt`. Page-only.

**P3-5 Em-dash-free copy is fine; "Review suggestions →" and "Next area →" use arrows in text with 17-23 px tall targets** (sidebar dashed box at `render_site.py` shell, `features_page.py:390`). Command: `adapt`. Shared (sidebar box) + page.

**P3-6 Footer** shows `develop · — · 2026-08-19` (SPEC: branch · short sha · built date time): sha is `—` and the time is missing. Command: `clarify` only if the data exists; otherwise leave (do not invent). Shared (`render_shell_footer`).

## What works (keep)

- Progress bar + "5 of 156 reviewed / 5 confirmed" matches the mock's copy and is accessible by value.
- Selection model: row list + one detail, undo toast, auto-advance to the next pending item, keyboard accelerators (the functionality is richer than the mock).
- No-JS fallback keeps every row as an anchor to its panel and all forms as real POST forms.
- Muted `#4f5d75` and ink contrast are well above AA; no horizontal overflow at 390 or 1440.
- Row design (label + mono entry + badge, accent inset on the selected row) follows the mock.

## Differences from the mock (Features.dc.html)

1. Title: mock h1 "Features" Instrument Serif 44 px / line-height 1.1; page 25.6 px Geist 600.
2. Header: mock has lead sentence left and progress block right on one row (flex-end, bar 8 px, label 14 px); page puts counts line, `serve_site.py` note, `perf-coach` h2, lead, then progress on separate rows. The `<h2>perf-coach</h2>`, "156 features · 7 areas" line and the serve_site note are not in the mock.
3. Source strip (152 Your docs / 4 Code signals / 0 LLM… / 5 You confirm) not in the mock.
4. Filter row: mock chips are 40 px high, 14 px Geist 500, ink pill for the active one, a vertical separator between status chips (To review, Confirmed, Dismissed) and flag chips (Has a screen, Likely duplicates), and the mono shortcut line on the right; page chips are 35 px high, 12 px, no separator, counts on every chip (mock only on status ones), no shortcut line.
5. "Review queue 151" heading above the list: not in the mock.
6. List card: mock has max-width 520, white bg, 12 px radius, row min-height 64, badge pill with tinted background (`#fbeee8` / `#a63a19` to-review, `#e6f2ea` / `#1f6b3d` confirmed, `#eceef2` dismissed); page list is 434 px, 8 px radius, outlined (not filled) badge in mono 12.8 px, and the row is a link not a button.
7. Detail panel: mock is a white card, 24 px padding, min 560 px wide, with status badge top right, kind line "SUGGESTED · RACING" (mono 12 caps), feature title in Instrument Serif 34 px, summary 15 px / 1.5. Page: 258 px wide, 16 px h3, the badge is a plain word (`candidate`) inline after the title, summary absent for this item (the page hides summaries that restate the label, `features_page.py:284`; fine, not a defect).
8. Actions: mock row: Confirm (44 px, ink, 600), "Merge into [select]" group, Rename (button), Dismiss, all 44 px with 8 px radius. Page: native 21 px buttons, Merge into as input + button, Rename as input + button (mock Rename is a single button that edits), stacked on 4 lines at this width.
9. Below the actions the mock has two columns: "Where you see it" (Shot frame with browser bar, 190 px, caption "UAT · Races · 7 Dec 12:29", link "All captures of this screen →") and Evidence (Entry point, Files, Found by, merge hint). Page: "Where you see it" is absent for this feature (0 features with a screen; legitimate), and Evidence is a single column with only "Found by: docs" and the disabled "No Wiki / Diagram / Logic wiki / Trace / Map" tile; no Entry point or Files lines; merge hint box soft tint missing (page hint is a hard accent border).
10. Page frame: mock main is 1440 max, padding 28/40, gap 20, with list 520 and panel beside it; page main is a 72ch (716 px) column with the 258 px panel beside a 434 px list and 412 px empty at the right.
11. Sidebar: mock board has none on this page (TopBar only), the generated page has the By area / By screen / By code sidebar (SPEC allows it on pages with one; it is the shell, not a page defect). On phone it takes the first 797 px.
12. Footer: mock `develop · 4af9811951e6 · built 2026-12-07 12:29`; page `develop · — · 2026-08-19`.
13. Area header: mock "Area: **Racing** · 6 suggestions" with `Next area →` in link blue; page matches the text but the link is accent orange `#bf4520` (underlined) and 23 px high.
14. Accent usage: mock uses the accent only for the selected-row bar and the to-review badge; page uses it for the "Review suggestions →" link, "Next area →", the to-review badge text, the dashed sidebar box and the hint border (5 places).
15. Keys: mock lists J/K, C, M, D (SPEC adds R); page implements all but shows none.
