# UX pass: Phase 1 summary (lookout)

Sources: the nine `ux-pass/lookout/*/report.md` files and `ux-pass/run-log.md`. Register: product. Source of truth: `docs/design/ui-v2/SPEC.md` and the `*.dc.html` boards.
Scope tags: **P0 to P2 are the unattended scope**. P3 items are listed in the reports and are out of scope unless a shared fix covers them for free.

## 1. Scores

| Page | Report | Critique /40 | Audit /20 | P0 | P1 | P2 | P3 |
|---|---|---|---|---|---|---|---|
| Overview (project home) | overview | 26 | 14 | 0 | 5 | 6 | 6 |
| Features (review) | features | 24 | 12 | 0 | 6 | 7 | 6 |
| Screens | screens | 24 | 11 | 0 | 4 | 7 | 3 |
| Wiki (feature wiki) | wiki | 24 | 11 | 0 | 6 | 5 | 7 (items 12-18) |
| Diagrams index | diagrams | 24 | 13 | 0 | 5 | 6 | 7 |
| Map (one feature) | map | 24 | 13 | 0 | 5 | 6 | 3+ |
| Trace | trace | 20 | 11 | 1 | 5 | 5 | 4 |
| Findings | findings | 20 | 11 | 2 | 5 | 7 | 5 |
| Resync panel | resync | 23 | 13 | 1 | 4 | 5 | 3 (items 10-12) |
| **Mean** | | **23.2** | **12.1** | 4 | 45 | 54 | |

The worst pages are Trace and Findings (20/40, 11/20), and both carry P0 defects. Nothing scored above "Acceptable". No page is a redesign: the gap is mostly missing surfaces, typography and touch targets, plus a handful of real bugs.

## 2. Top issues for lookout (by impact)

1. **P0 Findings JS crashes on the first row** (`lookout.js` findings block): Confirm and Dismiss lose their no-reload behaviour and row detail stays hidden. Findings P0-1.
2. **P0 Findings actions column is unreachable at 1440 and Finding/Feature text overlaps** (table wider than the column; 900 px strip on phone). Findings P0-2, P1-1.
3. **P0 Trace search results are injected into the top bar, not the page.** The replaced `</form>` is the shell search form, not the trace form. The fix is one line in glue code (`serve_site.py` `_trace_page`, `trace_view.py` `render_trace_html`). It sits at the edge of "UI only": make it a presentation-level fix (match the form by class) and do not touch trace logic. Trace P0-1.
4. **P0 Resync panel cannot be closed** (no ×, Esc or scrim) and on phone it traps the user. `render_site.py` L1486/L1580, `lookout.js` L36-43. Resync #1.
5. **The trace diagram is unreadable** (scaled to 0.21x, 18x4 px node links at 390) and the side panel sits below it instead of beside it. Trace P1-1, P1-2.
6. **Phone: content starts 600 to 1,400 px down** on every page, because the sidebar and a 4-row header stack above the `h1`. See shared item S1.
7. **The 72ch cap leaves 340 to 370 px of the 1440 screen empty** and squeezes grids and two-column layouts (Wiki, Features, Overview, Screens, Diagrams). See S2.
8. **Titles are Geist 700 at 25.6 px where the mock has Instrument Serif at 40 to 44 px.** See S3.
9. **No surface on cards, chips, panels** (Overview, Diagrams, Map: `--bg` where the spec has `--paper-2`; Map has the surface tokens inverted). See S4.
10. **Touch targets of 19 to 38 px** where the SPEC floor is 40 to 44 (all pages, 28 of 39 controls on Screens, 51 on Trace). See S5.
11. **Unstyled native controls**: Trace search, Features review actions, Findings select and buttons (fall back to Arial). See S5 and S7.
12. **Keyboard and screen-reader state is missing**: filter chips without `aria-pressed`, Findings row expand not keyboard reachable, nested `<main>` on Wiki, resync panel without dialog semantics, browser-default focus ring everywhere. See S6.

## 3. Shared issues (fix once at the shared component, then re-verify the listed pages)

| ID | Issue | File and lines | Pages hit | Priority |
|---|---|---|---|---|
| S1 | **Phone shell**: header wraps to 4 rows (to y≈220), sidebar (By area tree plus review box) sits above the `h1`, search placeholder truncated, project switcher links 39 px. Collapse the sidebar into a `<details>` or move it after the content under 720 px, keep the nav on one scrolling row. Must work with JS off (sidebar tabs are hidden with JS off, Overview P2-5). | `render_site.py` ~L1286, L1535+, L1619 (`@media max-width:720px`), sidebar L1765-1793 | All nine | P1 |
| S2 | **72ch cap** `.inner > *:not(.table-wrap) { max-width: 72ch }`. Add a page-class opt-out (`.fp`, `.wiki-layout`, `.sc-grid`, `.dx-grid`, `.ph-*`, `.trace-feature`) rather than removing the rule for prose pages. | `render_site.py:1196`, `site/style.css:58` | Overview, Features, Screens, Wiki, Diagrams, Findings, Trace | P1 |
| S3 | **Page title style**: global `h1 {font-size:1.6rem}` bold Geist. Use the existing `.page-title` (Instrument Serif, `lookout.css:75-77`, `--font-title`); the mock is 44 px on most boards, 36 px on Resync. Drop the mono crumb above titles where the mock has none (Diagrams, Findings). Map has an `h2` title and no `h1`; Findings has a duplicate `h1`. | `render_site.py:1201`, `site/style.css:63`, `lookout.css:75` | All | P1 |
| S4 | **Surfaces and tokens**: `--bg` used as a card background; map surface tokens inverted; `--ink-2` undefined so "muted" rules do nothing; `--rule` 1.37:1. Define `--ink-2` (or switch to `--muted`), use `--paper-2` for cards, chips and panels. | `lookout.css:76`, `:15-20`; `project_home.py:566-594`, `diagrams_index.py:26`, `lookout.css` `.mp-*` | Overview, Diagrams, Map, Screens, Features | P1 |
| S5 | **Controls and touch targets**: `.chip` (28 min-height, wins over `.filter-chip` 40 by source order, renders 35), `.btn` / `.btn-secondary` 44 px, `.tp-btn`, plain links at 19 to 22 px. Make `.filter-chip` the one chip, remove the later `.chip` min-height, give small inline links padding to reach 44 px on phone. Add `font-family: inherit` for `select` and `button` (they fall back to Arial). | `lookout.css:78-92`, `:157`, `:168`, `site/style.css:290` | Features, Screens, Diagrams, Findings, Map, Trace, Overview | P1 |
| S6 | **Focus and state semantics**: no `:focus-visible` rule except `.card`; the shell search has `outline:none`. One accent focus ring for `a, button, summary, input, select, .chip, .filter-chip, .btn`. Filter chips and view switches need `aria-pressed` (the shared `.mp-switch` already does); `role=progressbar` needs a name. | `lookout.css` (new rule), `render_site.py:1277`, `:1573`, `lookout.js:328-345` | All | P1 |
| S7 | **Resync panel as a shared component**: dismiss (×, Esc, scrim, return focus), `role=dialog`, `aria-expanded`, `role=status`, scrim, step-mark glyphs, bordered scope rows, `accent-color`. Move its inline CSS into `lookout.css`. The panel is on every page, so check one page per package afterwards. | `render_site.py` L1486, L1575-1607; `lookout.js` L36-43, L538-560 | All (shell) | P0 for dismiss, P1 to P2 for the rest |
| S8 | **Link colour**: global `a {color: var(--accent)}` makes every link orange. The spec has link `#2e5aa8` and at most 2 accent elements per view. Introduce or use a link token and scope it first to the content area. Wiki and Map both flag this and Wiki asks for an orchestrator decision. | `render_site.py:1208` | Wiki, Map, Trace, Overview (all prose pages) | P2 |
| S9 | **Fonts**: Google Fonts link asks for Geist 400/600, the CSS uses 500 and 700 (synthesised); the link is render-blocking. Request 400, 500, 600, 700 with `display=swap`. | `render_site.py` ~L1134 | All | P2 |
| S10 | **Footer stamp** shows `develop · — · 2026-08-19`: sha missing, no "built", no time. The fix is only valid if the build data exists. If not, hide the empty field. Do not invent a value. | `render_site.py` `render_shell_footer` | All | P3 (do if the data exists) |
| S11 | **Type scale**: `code {font-size:.875em}` gives 11.8 and 13.1 px. Use fixed px. | `render_site.py:1213` | Wiki, all | P3 |
| S12 | **Sidebar extras**: mono "lookout" caption, duplicated brand, dashed review box with 17 to 23 px arrow links. | `render_site.py` sidebar | Trace, Map, Features, Overview | P2 |
| S13 | **Shared diagram renderer**: SVG sizing makes diagrams unreadable on phone. A scoped override `.trace-diagram svg {min-width}` in `lookout.css` is preferred over editing the renderer. | `diagram_render.py` L331/L420 | Trace, Map, Diagrams | P1 |

## 4. Fix plan

Order of work. Shared components first (one worker at a time, because they all touch `render_site.py` and `lookout.css`), then one work package per page, then a final recheck. After each package: run the detector on the page, screenshot at 1440 and 390 with JS on and off, compare with the board.

### Phase 2a: shared components

| Pkg | Scope | Files | impeccable commands | Priority |
|---|---|---|---|---|
| A1 | Resync panel dismiss, dialog semantics, scrim, step marks, scope rows, CSS moved to `lookout.css` (S7) | `render_site.py` L1486-1607, `lookout.js` L36-43, L538-560, `lookout.css` | `harden`, `normalize`, `clarify`, `adapt`, `colorize` | P0 + P1 + P2 |
| A2 | Tokens and base: `--ink-2`, surfaces, focus ring, chip and button unification, form-control font, link colour, fonts link (S4, S5, S6, S8, S9) | `lookout.css`, `site/style.css`, `render_site.py:1134,1208,1277,1573` | `normalize`, `harden`, `typeset`, `colorize` | P1, P2 |
| A3 | Shell and layout: `.page-title` on `h1`, 72ch opt-out classes, phone shell and sidebar order, sidebar extras (S1, S2, S3, S12) | `render_site.py:1196,1201,1286,1535-1619,1765-1793`, `site/style.css:58,63` | `typeset`, `adapt`, `normalize`, `distill` | P1, P2 |
| A4 | Diagram sizing on phone with a scroll container and a minimum width (S13) | `lookout.css` `.trace-diagram`, `.mp-diagram` | `adapt` | P1 |

### Phase 2b: per-page packages (after A1 to A4 land)

| Pkg | Page | Remaining work after the shared fixes | Commands | Priority |
|---|---|---|---|---|
| B1 | Findings (20/11) | Fix JS crash on first row; make actions reachable and stop text overlap; phone card rows; row expand as a real button with `aria-expanded`; chip and row state; drop leaked "new" and status wording; plain-language titles; non-blocking error message instead of `alert`; one `h1`; touch targets. | `harden`, `adapt`, `clarify`, `distill`, `normalize` | P0, P1, P2 |
| B2 | Trace (20/11) | Fix result injection (class-based form match); styled search input and button; side panel beside the diagram; index list distilled and chips; panel buttons use `.btn`; filler rows removed; text-list fallback grouped in `<details>`; selected-node cue; toolbar and hint; touch targets. | `harden`, `adapt`, `normalize`, `distill`, `clarify` | P0, P1, P2 |
| B3 | Features (24/12) | Detail panel width and layout; review buttons from shared `.btn`; remove raw "candidate" and the leaked note; show keyboard shortcuts on desktop only; phone panel scrolls into view on pick; chip semantics; counts strip; intro stack; disabled tile contrast; merge target label; page weight. | `adapt`, `normalize`, `typeset`, `clarify`, `harden`, `distill`, `optimize` | P1, P2 |
| B4 | Screens (24/11) | No-JS dead controls; Before/after link target; dark mode hard-coded colours to tokens; phone controls; title; grid width; empty state; zero-result message; lazy images with dimensions. Note: the served vault has no capture, so the populated state was checked on a synthetic fixture. | `harden`, `colorize`, `adapt`, `typeset`, `clarify`, `distill`, `optimize` | P1, P2 |
| B5 | Wiki (24/11) | Two-column layout order; one nav instead of two; phone horizontal scroll and cut-off code links; display face for title and step numbers; nested `<main>` removed; targets; verified cards quieter (the flagged step stands out); API section; empty states; step-number aria-label. | `adapt`, `normalize`, `distill`, `typeset`, `harden`, `clarify`, `bolder` | P1, P2 |
| B6 | Map (24/13) | One runtime-column diagram instead of three stacked bands; cue for clipping and scroll on phone; surface tokens; single picker, no duplicate lists; selected panel tied to the diagram; `h1`; link colour; targets; focus; small labels; sparse layout. | `distill`, `layout` (via `normalize`), `adapt`, `typeset`, `harden` | P1, P2 |
| B7 | Overview (26/14) | Hierarchy (title, Start here, numerals); card surfaces; touch targets; Data sources action links; undefined `--ink-2`; "How it runs" strip wrapping; feature card summaries; Start here copy; Recent changes section; empty line. | `typeset`, `normalize`, `adapt`, `clarify`, `distill`, `quieter` | P1, P2 |
| B8 | Diagrams (24/13) | Card surface; title; reason copy and grammar; missing cards put the reason and Build button in the band; filter chips on `.filter-chip` with `aria-pressed`; Build button; grid columns; chip counts (built of total). | `normalize`, `typeset`, `clarify`, `distill`, `harden`, `adapt` | P1, P2 |
| B9 | Resync page (23/13) | Page-level items not covered by A1: sign-in state honesty; progress list on phone; spacing and alignment; copy; post-run state. | `clarify`, `harden`, `adapt`, `distill` | P1, P2 |
| C | Final recheck | Re-run critique and audit for every page, fix regressions, update this table. | `polish`, `audit`, `critique` | |

P3 items (hard-coded colour fallbacks, em dashes, footer sha, type scale, toast and arrow targets, step aria-labels) are not in scope for the unattended run, except where an A-package change fixes them for free. A one-line token swap such as `#666` to `var(--muted)` is cheap during a page package and may be taken along.

## 5. What failed or is missing

- **Screens worker log is anomalous.** `p1-screens` took 706 s and cost $1.07, but the run-log shows `in=4 out=127 cacheRead=0`. The report file exists and is complete (read and scored), so the usage line is probably an accounting artefact of a resumed or compacted session. Do not read it as a failed run.
- **Phase 0 ran twice.** The first `p0-setup` attempt (10:08) was superseded by the second (10:10). Cost counted once below.
- **Screens page was not measured on real data.** The served vault has no capture (`vault/projects/perf-coach/screens/` is absent), so the live page shows only the empty state. The populated state comes from a synthetic fixture built with the real `screens_page.build()`. Findings on the populated state (card layout, compare images) need a recheck once a real capture exists.
- **Footer sha is a data gap, not a UI bug.** Six reports flag `develop · — · 2026-08-19`. Fix only if the build already records the sha and time.
- **Trace P0-1 is in glue code.** It is the one fix that touches server-side rendering. It is a presentation-level fix (which `</form>` is replaced), but the orchestrator should confirm it fits "no backend logic change" before the worker starts.
- **Wiki issue 7 needs an orchestrator decision**: changing `a` colour is global (S8). Fix S8 once in A2 and let Wiki and Map follow.
- **Detector results** were mostly false positives (Geist overused font, single font, numbered markers); real hits: em-dash overuse on Trace (51) and Wiki (20).
- **Nothing was changed in Phase 1.** All reports are read-only; only report files, shots and measure scripts were written. `ux-pass/run-log.md` is modified in the working tree and not yet committed.
- **Not covered by any report**: the vault index pages other than these nine (for example a standalone settings or sprint page, if present in `ux-pass/lookout/pages.md`) and any page that needs a login or live Neon data.

## 6. ICA usage per worker (from run-log.md)

| Worker | Time | Input tokens | Output tokens | Cache read | Cost (USD) |
|---|---|---|---|---|---|
| p0-setup (attempt 1, superseded) | 82 s | 36 | 3,880 | 515,577 | 0.175 |
| p0-setup (attempt 2) | 118 s | 50 | 9,580 | 868,803 | 0.265 |
| p1-overview | 280 s | 42 | 29,829 | 1,524,532 | 0.697 |
| p1-features | 229 s | 44 | 25,521 | 1,428,790 | 0.604 |
| p1-screens | 706 s | 4 (see section 5) | 127 | 0 | 1.066 |
| p1-wiki | 382 s | 72 | 33,717 | 2,680,508 | 0.845 |
| p1-diagrams | 208 s | 42 | 22,436 | 1,338,510 | 0.567 |
| p1-map | 137 s | 28 | 14,925 | 660,503 | 0.404 |
| p1-trace | 227 s | 46 | 21,231 | 1,545,590 | 0.613 |
| p1-findings | 249 s | 56 | 26,743 | 1,876,726 | 0.689 |
| p1-resync | 167 s | 24 | 18,562 | 457,942 | 0.358 |
| **Phase 1 total (nine pages)** | 2,585 s | 358 | 193,091 | 11,513,101 | **5.843** |
| **Phase 0 + 1 total** | | | | | **6.283** |

Phase 1 ran one worker at a time (`MAX_PARALLEL=1`), about 43 minutes wall clock. The p1-summary worker (this file) is not included because it was still running when the log was read.
