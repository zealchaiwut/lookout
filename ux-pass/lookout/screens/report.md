# Screens page: Phase 1 diagnosis (read only)

Page: `/perf-coach/screens/index.html`. Mock: `docs/design/ui-v2/Screens.dc.html`. Rules: `docs/design/ui-v2/SPEC.md` (Screens row). Register: product.
Source: `screens_page.py` (generator, CSS string L22-52, `build` L194-299), `site/assets/lookout.css`, `site/style.css`, `site/assets/lookout.js` L589-623, shell in `render_site.py`.

## How this was measured

The served vault has **no capture** (`vault/projects/perf-coach/screens/` does not exist). The live page therefore only shows the empty state plus "How capture works", so two states were looked at:

- **Live, empty state**: the real page at :9150, 1440 and 390, JS on and off.
- **Populated state**: `fixture.py` (this folder) calls the real `screens_page.build()` on a synthetic vault (6 routes, 2 captures, grey placeholder PNGs, 1 not-captured route, 2 changed routes). It wraps the output in the real shell and CSS. It does not touch the vault or any code. Layout, controls and states are real; image content is not. The fixture has no `uat.base_url` and no sign-in state, so the Source chip text and the green "Signed in" chip were not exercised.

Measured with Playwright (`measure.py`, `shot.py`), contrast computed from the tokens in `site/assets/lookout.css`, detector run on the saved html.

Screenshots (all in `ux-pass/lookout/screens/shots/`):

| File | What |
|---|---|
| `screens-1440.png`, `screens-390.png`, `screens-390-nojs.png` | live, empty state |
| `populated-1440.png`, `populated-390.png`, `populated-1440-nojs.png` | fixture, populated state |

## Scores

### Critique (Nielsen): 24 / 40, Acceptable

| # | Heuristic | Score | Key issue |
|---|---|---|---|
| 1 | Visibility of system status | 2 | The empty state does not say when the last capture ran or whether sign-in works. Filter/viewport buttons give no `aria-pressed`. Last-capture time and sign-in chips only exist once a capture exists. |
| 2 | Match system / real world | 3 | Plain wording. The route `/plans/{plan_id}` becomes the title "Plans › {Plan Id}". |
| 3 | User control and freedom | 2 | A filter with count 0 can still be pressed and leaves a blank grid with no "clear" or message. |
| 4 | Consistency and standards | 2 | Own CSS (`.sc-seg`, `.sc-chip`, `.sc-box`) beside shared `.chip`, `.panel`, `.badge`. Two chip shapes, two button-group styles. |
| 5 | Error prevention | 2 | "Before / after" link can point at an anchor that is never rendered (see P1-2). |
| 6 | Recognition vs recall | 3 | Labels visible; filter counts shown. Card links are 21 px tall text, easy to miss. |
| 7 | Flexibility / efficiency | 2 | No keyboard path beyond Tab; no phone-friendly jump to a changed screen. |
| 8 | Aesthetic and minimalist | 3 | Calm. Empty state centers a numbered list (misaligned) and the 72ch cap leaves a two-column grid in a 1440 window. |
| 9 | Error recovery | 3 | Not-captured cards give reason and fix. Empty state gives 3 steps. Good. |
| 10 | Help and documentation | 4 | "How capture works" with the real config block is exactly right. |
| | **Total** | **24 / 40** | |

Cognitive load: 2 failed checklist items (visible options at the top: 2 + 1 + 3 = 6 controls in two rows plus the shell's 8 nav items; hierarchy on the page title is weak). Moderate.

Product slop test: passes. It looks like the rest of the tool. The detector's two hits are not real (see below).

### Audit: 11 / 20, Acceptable

| # | Dimension | Score | Key finding |
|---|---|---|---|
| 1 | Accessibility | 2 | Toggle buttons without `aria-pressed`; hit areas under 44 px; dark-mode contrast 1.03:1 on the viewport switch. |
| 2 | Performance | 3 | Card images are `loading="lazy"`; compare images are not (L287-288). Full-size PNGs, no width/height attributes. |
| 3 | Responsive | 2 | No horizontal page scroll at 390 (measured, scrollWidth 390). But 28 of 39 targets under 44 px; config `<pre>` scrolls inside its box (360 > 316); shell + sidebar push the h1 650 px down. |
| 4 | Theming | 1 | 12 hard-coded hex values in the page CSS; dark mode breaks. |
| 5 | Anti-patterns | 3 | Detector: `overused-font` (Geist) and `single-font`. Both come from the fixed design system (DESIGN.md/mock use Geist + Instrument Serif), not from this page. Treat as false positives. Real tell: none. |
| | **Total** | **11 / 20** | |

Counts: P0 0, P1 4, P2 7, P3 3.

## Measurements

- Contrast, light tokens: muted on paper 6.11:1; accent link on paper 4.71:1 (passes AA, thin margin); accent on accent-tint-2 4.81:1; badge `#a63a19` on `#fbeee8` 5.71:1; ok chip 5.65:1; `--soft` on paper 2.56:1 (not used on this page).
- Contrast, dark: `.sc-seg` background is hard-coded `#e8eaef` and `.on` is `#fff`, while text uses `var(--text)` which becomes `#e6e6ea` in dark mode. That is **1.03:1** (inactive) and **1.24:1** (active). `.sc-chip.ok` is hard-coded `#1f6b3d` on the dark paper `#16161a`: **2.77:1**. Computed from the tokens; the dark render was not screenshotted.
- Targets (identical at 1440 and 390): 39 interactive elements, 28 under 44 px high. Page-specific: Desktop/Phone buttons 38 px, filter chips 35 px (mock 40), card links "Before / after" / "Diagram" 21 px, "How capture works" link 21 px. Shell/sidebar ones (brand 40, project list 39, tabs 36, summaries 20, search 21) belong to shared components.
- Overflow: none at either width. `<pre>` inner scroll at 390: 360 px content in 316 px box.
- h1: 25.6 px Geist (`site/style.css:63`, 1.6rem). Mock: 44 px Instrument Serif.
- Above-the-fold at 390 (empty state): top bar 4 rows (to y=220), sidebar to y=590, h1 at y=650 of a 900 px viewport.
- Without JS (populated): Desktop **and** Phone grids both render, stacked (page grows 2793 → 3757 px); the Desktop/Phone buttons and the three filters do nothing.

## Issues

### P1

**P1-1. Dead controls without JavaScript; both viewports stack**
- Where: `screens_page.py:262-263` (both grids always in markup), `:295-298` (buttons), `lookout.js:589-615`.
- Evidence: `populated-1440-nojs.png`: the Desktop grid, then the Phone grid, directly below it; viewport switch and 3 filter chips render as live-looking buttons that do nothing. The rules in SPEC say every page must still show its content without JS. The content does show, but the controls lie.
- Command: `harden`.
- Scope: page-only (generator + the `[hidden]`/no-js CSS in the same file; a `no-js` class on `<html>` would need `lookout.js` or a `<noscript>` style, shared by nothing else).
- Shot: `shots/populated-1440-nojs.png`.

**P1-2. "Before / after" link can lead nowhere**
- Where: `screens_page.py:249-250` adds the link whenever `changed` is set; `:265-269` skips the section when the previous PNG file is missing.
- Evidence: link href `#cmp-<slug>` with no matching `id` when `prev.is_file()` is false. Also the link appears in the Phone grid, but the compare section only shows desktop-width images.
- Command: `harden`.
- Scope: page-only.
- Shot: `shots/populated-1440.png` (cards 1 and 2).

**P1-3. Dark mode: hard-coded colors break the page**
- Where: `screens_page.py:25` (`#e6f2ea`, `#1f6b3d`), `:27` (`#e8eaef`), `:30` (`#fff`), `:42` (`#fbeee8`, `#a63a19`), `:44` (`#bf4520`, `#fdf6f3`), `:51` (`#f5f5f5`), plus fallbacks `#666`, `#bf4520` in `var()` calls. Also undeclared tokens `--muted, #666` is fine, but the page mixes `--bg/--border/--text` (style.css aliases) with the tokens in `lookout.css`.
- Evidence: contrast 1.03:1 and 1.24:1 on the viewport switch, 2.77:1 on the signed-in chip (see Measurements). The tokens `--ok-bg`, `--ok`, `--accent-tint`, `--kind-bug`, `--accent-tint-2`, `--rule`, `--paper-2` already exist with dark variants.
- Command: `colorize` (tokens only, no new color) or `normalize`.
- Scope: page-only (the CSS string lives in `screens_page.py`).
- Shot: none (computed from tokens; not rendered).

**P1-4. Controls are unreachable on a phone, and the page is used on a phone**
- Where: `screens_page.py:28` (`.sc-seg button` 38 px), `site/assets/lookout.css:83` (`.chip` min-height 28; measured 35), `:43` `.sc-links` 21 px high, 12 px apart.
- Evidence: 28 of 39 targets under 44 px; the three filter chips wrap to two rows at 390. Card links 52-84 px wide, 21 px tall, 12.8 px gap.
- Command: `adapt`.
- Scope: page-only for `.sc-seg`, `.sc-links`; the `.chip` height is shared (`site/assets/lookout.css:78-83`, `site/style.css:290`). Use the shared `.filter-chip` (40 px) instead of `.chip`, as the mock does.
- Shot: `shots/populated-390.png`.

### P2

**P2-1. Page title is a plain 25.6 px sans heading, not the mock title**
- Where: `site/style.css:63` (`h1 { font-size: 1.6rem }`), page emits bare `<h1>` (`screens_page.py:201`). `.page-title` (44→40 px Instrument Serif) exists at `site/assets/lookout.css:75`.
- Evidence: measured 25.6 px Geist vs mock 44 px Instrument Serif. Title is weaker than the 14 px "Capture now" button in the hierarchy; the chip rows and the title read as one block.
- Command: `typeset`.
- Scope: shared (`site/style.css`, `lookout.css`); a page-only fix is to add `class="page-title"` in the generator.
- Shot: `shots/populated-1440.png`.

**P2-2. Content column capped at 72ch: two-column grid on a 1440 window**
- Where: `site/style.css:58` (`.inner > *:not(.table-wrap) { max-width: 72ch }`) applies to `.sc-grid`, `.sc-box`, `.sc-bar`.
- Evidence: grid is ~720 px wide inside a 1168 px content area; only 2 cards per row, 55% of the width empty (see right half of `populated-1440.png`). Mock: main is up to 1360 px, grid `auto-fill`.
- Command: `layout` is not on the allowed list; use `normalize`.
- Scope: shared rule; fix page-only by overriding for `.sc-grid` and `.sc-box`, or by an exception in `site/style.css`.
- Shot: `shots/populated-1440.png`.

**P2-3. Empty state: centered numbered list**
- Where: `site/assets/lookout.css:105` (`.empty-state { text-align: center }`) applied to `<ol>` with 3 steps (`screens_page.py:157-159`).
- Evidence: list numbers hang at the left and text is centered, so each step starts at a different x (`screens-1440.png`: steps at x=464, 464, 364). Extra ~50 px of top padding above the h2. Steps wrap awkwardly at 390.
- Command: `clarify` (left-align steps; keep the heading centered or left).
- Scope: the `text-align` is a shared component (`lookout.css:105`), so fix with a page-scoped override, or in the shared rule if other empty states have lists.
- Shot: `shots/screens-1440.png`, `shots/screens-390.png`.

**P2-4. Empty state shows config box as a second large panel; Capture now has no context**
- Where: `screens_page.py:203`.
- Evidence: with no capture, the first screen (1440) holds a button, an empty-state card and a full second card with a `<pre>`. "Capture now" opens the Resync panel but nothing on the page says what that does (time, sign-in state). The chips that would tell sign-in state (`:223-226`) appear only with a capture.
- Command: `distill` (collapse the config box into the empty state, or show sign-in state in the empty state).
- Scope: page-only.
- Shot: `shots/screens-1440.png`.

**P2-5. Placeholder-like and raw values leak as copy**
- Where: `screens_page.py:220` renders `Source · UAT ` even when `base_url` is empty (SPEC: placeholders are not copy, show real value or hide). `:115-121` `_title()` turns `/plans/{plan_id}` into "Plans › {Plan Id}" (mock: "Plan detail"). `:134-135` config box shows `https://your-uat-app.example` and `your-sample-id` as if real.
- Evidence: `populated-1440.png`: chip "Source · UAT", card "Plans › {Plan Id}". The config sample is a template by design, but it is not marked as an example.
- Command: `clarify`.
- Scope: page-only.
- Shot: `shots/populated-1440.png`.

**P2-6. Filter and switch state not announced; zero-result filter is blank**
- Where: `screens_page.py:291, 296-297`; `lookout.js:603, 610` toggles class `on` only.
- Evidence: no `aria-pressed`/`aria-current`; shared `.mp-switch` uses `aria-pressed` (`lookout.css:125`). The grid container has `aria-label` on a plain `div` (`:262`) with no role. "Changed since last capture · 0" can be selected and yields an empty page.
- Command: `harden`.
- Scope: page-only (generator + `lookout.js:589-615`).
- Shot: `shots/populated-1440.png`.

**P2-7. Compare images are not lazy and carry no dimensions**
- Where: `screens_page.py:287-288` (`<img>` without `loading`, `width`, `height`); card images `:259` have `loading="lazy"` but no dimensions.
- Evidence: each changed route loads two full-size PNGs at page load even below the fold; the phone grid, hidden by JS, still loads in no-JS. The page grew from 2793 to 3757 px without JS, so the layout is not stable between states.
- Command: `optimize`.
- Scope: page-only.
- Shot: `shots/populated-1440-nojs.png`.

### P3

**P3-1. Card layout differs: badge sits beside the title, not at the far edge; links are underlined accent-colored text.** `screens_page.py:261`; mock uses `justify-content: space-between` and 13 px blue links. Page-only. `quieter`/`normalize`. Shot `populated-1440.png`.

**P3-2. Raw one-off CSS where shared classes exist.** `.sc-box` ≈ `.panel` (`lookout.css:77`), `.sc-badge` ≈ `.badge-to-review` (`:97`), `.sc-chip` ≈ `.chip`, `.sc-missing` ≈ `.missing-source` (`:106`). Page-only. `normalize`.

**P3-3. Shell above the content at 390 (shared).** Top bar wraps to 4 rows (to y=220), search placeholder is truncated ("Search features, APIs, file"), and the sidebar (By area tree + review box) comes before the h1 (h1 at y=650). Shared: `render_site.py` shell CSS, `site/style.css:149-154`. `adapt`. Shot: `shots/screens-390.png`. (Probably already reported on the overview page.)

## Detector

`detect.mjs --json site/perf-coach/screens/index.html`: 2 findings, both warnings, both about the font stack (Geist; "single font" because the Instrument Serif and Geist Mono only appear in CSS variables, not on this page's text). False positives: the fonts are defined by the design system.

## Differences from the mock (Screens.dc.html)

1. Title: 25.6 px Geist, not 44 px Instrument Serif.
2. Lead text: "Captured from the running UAT app on every Resync." vs mock "…, so each page of Lookout can show what the user actually sees."
3. Layout width: content capped at 72ch next to a sidebar (≈720 px grid, 2 columns); mock is a full-width main up to 1360 px with no sidebar on this board. SPEC allows a sidebar "on pages that have one", so confirm whether Screens should keep it.
4. Header: mock puts the chips + lead on the left and Desktop/Phone + Capture now on the right, aligned to the chips' bottom. Page stacks chips, then a separate row with the switch and button.
5. Chips: mock white pill with 5/10 px padding and 13 px text; page uses 1 px `--border` + `--bg` (grey, not white), `.3rem .7rem`. "Source · UAT [base url]" shows no URL in the fixture; "Last capture" showed the raw stamp until the stamp format was matched.
6. Viewport switch: mock inactive buttons have no hover/fill, active white with bold; page matches in light mode only (hard-coded). Buttons are 38 px high; mock 44 px (button) in a 3 px padded group.
7. Filters: mock = three 40 px pills, active ink, "Changed" with accent border + accent text (white fill), others neutral. Page: all three are the `.chip` (35 px), same look except the active one; "Changed" has no accent treatment. Counts match in form ("All · N").
8. Cards: mock caption chip sits inside the shot frame; page puts a plain caption strip under the image. Mock shows the url in the browser bar as `uat.perf-coach/training/log`; page shows the route only (`/training/log`) when no base_url. Badge position and link sizes differ (P3-1).
9. Not-captured card: mock is the same height as a shot (centered text, reason, mono route, one link) with the title "Plan detail" below; page uses a left-aligned card that stretches to row height, title inside the card (bold) and "Plans › {Plan Id}". It also appears in the Phone grid too.
10. Before/after section: mock header is a row (title left, "Changed areas outlined · code changes in between: <linked hashes>" right); page stacks them and shows commit hash + title as plain text, not links. Mock figure labels are mono 12 px uppercase `30 NOV · BEFORE`; page uses `30 Nov 02:30 · BEFORE` in the body font. Outline box position is computed from the real bbox (correct, differs only by data).
11. "How capture works": mock is two columns (text left, `<pre>` right with border), 14 px text; page is single column with a heading underline, `<pre>` without border and 12.8 px text. Copy differs: mock mentions "test athlete, never expires" and "Log in to UAT"; page says "`lookout login`".
12. Sign-in chip: mock "Signed in · test athlete" in green; page renders it only if `signin_state()` succeeds (not exercised here, no uat config in the vault).
13. Empty state (no capture): not in the mock; page shows a centered dashed card, then the config box. Nothing to compare except the shared `.empty-state` look.
14. Section landmarks: mock uses `<section aria-label="Filters">` and `<section aria-label="Captured screens">`; page uses `div` with `aria-label` and no role for the grid.

## Files in this folder

`report.md` (this), `shots/` (6 PNGs), `fixture.py` (builds the populated fixture; output dirs `fixture/` and `fixture-vault*/` are scratch and can be deleted), `measure.py` (target/overflow measurement).
