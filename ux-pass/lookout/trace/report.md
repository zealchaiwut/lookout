# Trace page: phase 1 diagnosis (lookout, perf-coach)

Pages: index `/perf-coach/trace/index.html` and feature page `/perf-coach/trace/activity-sync-and-reconcile.html`. Mock: `docs/design/ui-v2/Trace.dc.html`, SPEC row "Trace". Register: product. Nothing was changed except files under `ux-pass/lookout/trace/`.

Source: `trace_view.py` (`render_trace_html` L364, `_search_form` L314, `render_trace_results` L293, `render_trace_feature` L397, `_panel_html` L538), `diagram_render.py` (`render_svg`, L331/L420 sizing), `serve_site.py` (`_trace_page` L405), `site/assets/lookout.css` L148-157 and L189, `site/style.css` (shared), `site/assets/lookout.js` L132-148 and L434-462.

Method: Playwright screenshots (1440 and 390, JS on and off), DOM measurements (`ux-pass/lookout/trace/measure.py`), token contrast computed from `lookout.css`, `detect.mjs --json` on the two saved html files. Live/overlay browser steps skipped (headless).

Screenshots, all in `ux-pass/lookout/trace/shots/`:
- `index-1440.png`, `index-390.png`, `index-1440-nojs.png`, `index-390-nojs.png`
- `index-q-1440.png` (query `?q=duplicate+activity+after+sync`), `index-empty-390.png` (no-match query, no JS)
- `feature-1440.png`, `feature-390.png`, `feature-1440-nojs.png`, `feature-390-nojs.png`

## Scores

### Critique: 20/40 (Acceptable, bottom of the band)

| # | Heuristic | Score | Key issue |
|---|---|---|---|
| 1 | Visibility of system status | 2 | Active nav and "Best match" exist, but the answer to a search is injected into the top bar (see P0-1). Selected node has no visible selection cue on the thumbnail diagram. |
| 2 | Match system / real world | 2 | `FEATURE`/`TABLE` tags, "From x render", "0 change(s)", "render" as a runtime. The mock says "Start from what you saw on screen; follow it back to the code and the data." |
| 3 | User control and freedom | 3 | Back link, plain links, text-list fallback. No way to clear the search. |
| 4 | Consistency and standards | 2 | Search input, button and list are unstyled browser defaults, while the shell next to them is styled (pill, chips, ink buttons). |
| 5 | Error prevention | 3 | Search is forgiving (fuzzy). No destructive actions. |
| 6 | Recognition rather than recall | 1 | The main object, the diagram, is a 2984 px wide SVG shrunk to 0.21x at 1440 and 0.09x at 390: text renders at about 2 px and 0.9 px. The user cannot recognise any box. |
| 7 | Flexibility and efficiency | 2 | Live filter and ?q= work with JS. Cmd+K belongs to the shell. No matches-as-chips on the index without a query. |
| 8 | Aesthetic and minimalist design | 2 | Index is a 28-row bulleted list of 6 features + 22 tables followed by a second list of the same 6 features (duplicate). Feature page repeats the same path 9 times in the text list. |
| 9 | Error recovery | 2 | Empty state exists (`render_trace_results`) and is useful, but plain, and lands in the header like the success state. |
| 10 | Help and documentation | 1 | One legend line. No "click a box" hint, no explanation of the stage columns. |
| **Total** | | **20/40** | Acceptable: significant improvements needed. |

Anti-patterns verdict (critique): not AI slop; it is unfinished. The shell (top bar, switcher, sidebar) follows the mock. The page body is raw HTML next to it. The detector's `overused-font` (Geist) and `single-font` hits are false positives here: Geist/Instrument Serif/Geist Mono are mandated by SPEC and the page does load all three; `single-font` is a detector misread ("only geist mono"). `em-dash-overuse` (51 on the feature page) is real but comes from `—` placeholders in the panel and in the title "Trace — perf-coach"; low value.

Cognitive load checklist failures: 5 of 8 (single focus, chunking, grouping, visual hierarchy, progressive disclosure) = high. Decision points: 28 list links plus 6 more on the index (34 vs the 4-item rule); 8 "Calls" links in the panel.

Personas: Casey (phone) cannot read the diagram and gets a clipped file path. Alex (power user) has to scan 28 rows to find the feature; no chips narrowing, no keyboard path to the diagram. Sam (a11y): unlabeled-by-visible-text input, 14 SVG link targets 18x4 px, `svg role=img` has no aria-label.

### Audit: 11/20 (Acceptable)

| # | Dimension | Score | Key finding |
|---|---|---|---|
| 1 | Accessibility | 2 | Trace input has `aria-label` but no visible label (`labels.length` 0) and no focus style of its own; SVG node links are 18x4 px (390) and 40x9 px (1440), far under 44 px; svg has `role=img` but `aria-label` null; `tp-btn` 22 px tall. Contrast of tokens is fine (below). |
| 2 | Performance | 3 | 62 lines of html, no layout thrash, panels are all in the DOM (16 panels, 1 visible). Fonts via one Google Fonts request, fine. |
| 3 | Responsive | 1 | 390 px: `dd`/`code` overflow to right=418 (page is clipped by `html,body{overflow-x:hidden}` in `style.css` L156, so the file path is cut off with no scroll); diagram shrinks instead of scrolling; 47 to 51 targets under 44 px high (list links 19 px tall). |
| 4 | Theming | 3 | Page rules use tokens (`--rule-solid`, `--paper`, `--text-muted` in L151-157). But the unstyled form/list inherit nothing; `.tp b` uses `--font-label` for the node name (mono, correct per spec); `lookout.css` L156 uses `--text-muted`, which is not in the token list shown at the top of the file (`--muted` is): verify it resolves (the colour renders, so a fallback exists in `style.css`). |
| 5 | Anti-patterns | 2 | Default browser controls (2px inset border, 0 radius, 13.3 px font) on the main task input; `1.6rem` bold sans h1 where the mock uses a 44 px Instrument Serif title (the h1 is the site-wide h1 rule, so every page differs from its mock). |
| **Total** | | **11/20** | Acceptable. |

Computed contrast from tokens (WCAG): accent #bf4520 on paper #f5f5f5 = 4.71, on white 5.14, on accent-tint #fbeee8 = 4.53; muted #4f5d75 on paper 6.11; ink 11.82; link #2e5aa8 6.13. All pass 4.5. `--soft` #9a9aa4 on paper = 2.56 (fails; not used on this page, but do not use it for text). Links are accent (#bf4520) rather than the mock's link blue #2e5aa8: passes contrast, but it makes every list row look like an attention element (SPEC: max 2 accent elements per view; index has 34 accent links, the feature page 23).

## Issues, ranked

### P0

**P0-1. Search results are injected into the top bar, not the page.**
- Where: `serve_site.py:418` `page.replace("</form>", "</form>" + results, 1)`. The first `</form>` in the page is the header's `.shell-search` form (`render_site.py:1480`), not `.trace-search`.
- Evidence: with `?q=duplicate+activity+after+sync`, "Best match: …" and three chips appear in the header between the nav and Resync, the search field is squeezed to about 120 px, and the header grows from 68 to about 204 px (`index-q-1440.png`). The empty state (`No trace matches…`) is injected the same way. The page body shows no answer at all. The user's primary task (symptom to feature) shows its result in the wrong place.
- Command: harden (fix where the result is inserted; match the form by class) then clarify for the copy. This is a server-side bug in glue code, so it is outside "UI only" by a hair: the fix is a one-line change of which `</form>` is replaced, no logic or contract change. Flag for the orchestrator.
- Scope: page-only (Trace), but the file is `serve_site.py`, not the generator.
- Shot: `shots/index-q-1440.png`, `shots/index-empty-390.png` (no-JS equivalent).

### P1

**P1-1. The trace diagram is unreadable at both sizes.**
- Where: `diagram_render.py:331` (width = columns + gaps = 2984) and `:420-421` (`width="100%"; max-width:{width}px; height:auto`) used by `trace_view.render_trace_svg` (L584). `.trace-diagram` has no overflow rule (measured `overflow-x: visible`).
- Evidence: viewBox `0 0 2984 808`; rendered 636x172 at 1440 (scale 0.21, 10 to 12 px text becomes about 2 px) and 278x75 at 390 (scale 0.09, under 1 px). The mock draws 13 nodes in a 1000x744 board at 1:1 with 13 px text and scrolls horizontally (`overflow-x:auto`). The real graph has 16 nodes. The diagram is the page's whole point.
- Fix direction: give `.trace-diagram` a scroll container and a minimum natural width (render at 1:1 or a scale of at least 0.8), reduce the 2984 px width (column gap/zone padding), keep the nodes as links. Fits the mock's stage columns: screen, API, service, called functions, table.
- Command: adapt (scroll container / min-width, phone), layout of the stage columns under normalize. Scope: shared component, `diagram_render.py` (also used by Map and Diagrams, so a page-scoped override in `lookout.css` `.trace-diagram svg { min-width: … }` is the safer first step), `site/assets/lookout.css` L149.
- Shot: `shots/feature-1440.png`, `shots/feature-390.png`.

**P1-2. Side panel sits below the diagram, not beside it; it is also 716 px wide.**
- Where: `trace_view._feature_section` (L338-342) emits `<figure>` then `<aside class="tp">`; `lookout.css` L151 `.tp` has no width or flex rules.
- Evidence: at 1440 the panel is x=312, w=716, below the diagram (`panel` measure); the mock is a 280 to 300 px aside to the right of the diagram, in a wrapping flex row (`flex: 1 1 280px; max-width: 300px`). Content at x>1030 is empty at 1440 (main column about 716 px wide, centre left, about 400 px of dead space on the right in both screenshots). The mock main is `max-width: 1440px; padding 28px 40px`.
- Command: layout/normalize. Scope: page-only CSS in `lookout.css` (`.trace-feature` wrapper) plus a wrapper element in `trace_view.py`. Shell `main` width limit lives in `style.css`/`render_site.py` (shared).
- Shot: `shots/feature-1440.png`.

**P1-3. The main task input and button are unstyled browser defaults.**
- Where: `trace_view._search_form` L314-318; no `.trace-search` rule exists in `lookout.css` or `style.css` (grepped).
- Evidence: input 397x21 (1440) / 153x21 (390), 13.3 px font, `2px inset` grey border, radius 0; button 50x21, grey `#efefef`, black text, radius 0. The mock: 48 px high, 1.5 px ink border, radius 10, 16 px text, a visible "Symptom" label. The placeholder (`Describe a symptom, e.g. duplicate activity after sync`) is cut to "Describe a symptom, e" because the field is 153 px (shot `index-390.png`), so the example the user needs is invisible. Target size 21 px vs 44 px required.
- Command: normalize (use the shell's search field style: 40 px+ pill input from `shell-search`) plus clarify (visible label, readable placeholder). Scope: page-only (new CSS in `lookout.css`), could reuse the shell search/button classes.
- Shot: `shots/index-1440.png`, `shots/index-390.png`.

**P1-4. Index page is an undifferentiated 28-row list plus a duplicate list; no per-feature chips, no symptom matches.**
- Where: `trace_view.render_trace_html` L364-394.
- Evidence: 28 `<li>` (6 `FEATURE`, 22 `TABLE`) with capital `FEATURE`/`TABLE` tags in plain body text (`.tag` has no styling: 15 px, ink, no background), then an `<h2>Features</h2>` list repeating the same 6 links. 34 accent-underlined links on a page whose SPEC allows 2 accent elements. The mock index is the search plus match chips plus the diagram of the best match; a list of 22 tables is not on the mock at all.
- Fix direction: keep the data, drop the duplicate Features list, show features first as chips/rows with the mock's chip style, tables behind a disclosure (details), links in link blue.
- Command: distill (remove the duplicate list, collapse tables), colorize (accent to link colour on links, quieter), clarify (`FEATURE`/`TABLE` as small mono labels). Scope: page-only (`trace_view.py` + `lookout.css`).
- Shot: `shots/index-1440.png`.

**P1-5. Touch targets and no-JS/phone usability.**
- Evidence (measured at 390): index: 51 interactive elements under 44 px; list links 19 px tall (22 table rows, 6 feature rows); SVG node links 18x4 px (14 of them, because the diagram is shrunk); `Open code on GitHub` 136x22; `Wiki` 27x22; `← Trace` 19 px; shell sidebar tabs and summaries 36/20 px (shared).
- Command: adapt. Scope: page rows (page-only); `.tp-btn` in `lookout.css` L157 (page), sidebar `summary`/tabs and shell project switcher links 39 px (shared: `render_site.py` inline shell CSS / `style.css`).
- Shot: `shots/index-390.png`, `shots/feature-390.png`.

### P2

**P2-1. Side-panel buttons are plain links, not the mock's primary/secondary buttons.**
- Where: `_panel_html` L560-562, `.tp-links` (`lookout.css` L157). Mock: full-width 44 px buttons, "Open code on GitHub" ink-filled, "Wiki: Sync and reconcile" outlined. Real: two underlined 22 px links, label just "Wiki".
- Command: normalize (reuse `.btn`/ink button style if present in `style.css`), clarify (label "Wiki: <feature>"). Page-only, `trace_view.py` + `lookout.css`.
- Shot: `shots/feature-1440.png`.

**P2-2. Panel rows: filler values and jargon.** Evidence: `Related settings —`, `Findings 0`, `History 0 change(s)`, `Runs on render` (the mock: "Runs on Render (web)"), kicker `SERVICE` with a plain `<b>` title. The mock hides empty rows and links the finding count ("1 finding: …", "History: 6 sprints touched this"). `tp-kicker` 12 px mono is fine; `tp dl` is a 2-column grid that overflows at 390: `dd` w=221 right=418 (>390) because the long `code` file path cannot wrap (`lookout.css` L155 has no `minmax(0,1fr)` / `overflow-wrap`).
- Command: clarify (copy, drop empty rows), harden (long-path wrapping). Page-only (`trace_view.py` L562-566, `lookout.css` L155).
- Shot: `shots/feature-390.png` (the "File" row reads `backend/services/reconcile` and is cut).

**P2-3. Text-list fallback is repetitive and the label is wrong.** Evidence: 9 "From x render" `h3` sections, each with one path `POST /api/strava/sync render → reconcile_workouts render → …`; the runtime ("render", lowercase, no separator) is glued to every node title via `_badge` (`trace_view.py` L284, L348-351). "Open as text list" is visible as a link but the list is always expanded below it, so the link only scrolls (SPEC: fallback; the mock keeps it in the diagram toolbar). The shared prefix repeats 8 times.
- Command: distill (group by shared prefix, collapse into `<details>`, runtime as a quiet mono label), clarify (heading "From <screen/API>"). Page-only (`trace_view.py` L345-353).
- Shot: `shots/feature-1440.png`, `shots/feature-1440-nojs.png`.

**P2-4. No toolbar over the diagram, no "Click any box" hint, no node count; title/intro copy is internal.**
- Evidence: mock has "Sync and reconcile / Overview · 13 nodes / Click any box to open it / Open as text list" above the diagram; real has none. Page intro: "Search a symptom (feature, node, symbol, file or table words). Each trace walks back from an endpoint to its sources." vs the mock's "Start from what you saw on screen; follow it back to the code and the data." Heading "Trace — perf-coach" has an em dash and a bold system sans (see mock differences).
- Command: clarify. Page-only.

**P2-5. Selected-node feedback only on the diagram, and weak.** `lookout.css` L150 changes the stroke to accent 2.5 px on `.node.sel`; with the diagram at 0.21x the cue is under 1 px. After P1-1 this largely resolves; also add a visible focus ring for `.node-link` (no `:focus-visible` rule on the page; grep of `lookout.css` finds no `focus` outside `.mp-box`).
- Command: harden (focus-visible) / normalize. Page-only plus shared (`lookout.css`).

### P3

**P3-1. Footer stamp says `develop · — · 2026-08-19`**: the short sha is replaced by a dash and the date lacks a time (mock: `develop · 4af9811951e6 · built 2026-12-07 12:29`). Shared: footer in `render_site.py` (`render_shell_footer`). Command: clarify. Applies to every page, the orchestrator may already track it.

**P3-2. `h1` styling**: global `h1 { font-size: 1.6rem }` (`style.css` L63) and bold Geist where the mock uses 44 px Instrument Serif 400 on every page. Shared. Command: typeset.

**P3-3. Sidebar "lookout" caption** (mono "lookout" above the By area/By screen/By code switch) has no counterpart in the mock; and the sidebar on this page lists features by area (calculations, integrations, plan) rather than anything trace-specific. Shared sidebar component. Command: distill.

**P3-4. Em dashes**: 51 `—` in the feature page body, 1 in the title; detector's `em-dash-overuse`. Command: clarify (use "—" only for empty values, a "None" in the panel).

## What works

- Shell, nav active state ("Trace" in ink), switcher, search, Resync match the TopBar board at 1440.
- Pages have all their content without JavaScript: both index and feature pages render the lists and the focal panel (`*-nojs.png` equal to the JS shots); a no-JS user can still follow every link. The only JS-dependent bits are live filtering and panel swapping.
- Token contrast passes (4.53 to 11.82:1 for the colours used).
- Empty state (no match) lists the five most traced features, a good recovery path.
- Diagram nodes are real links into code/wiki; the focal node is outlined in accent as in the mock.

## Mock differences (Trace.dc.html vs the served page)

1. Title: mock `Trace` in 44 px Instrument Serif regular, with a one-line tagline beside it; real `Trace — perf-coach` bold 25.6 px Geist, with a two-line legend below.
2. Tagline copy differs ("Start from what you saw on screen; follow it back to the code and the data.").
3. Search: mock is a 48 px labelled field with "Symptom", ink 1.5 px border, radius 10, value `duplicate activity after sync`; real is a 21 px default browser input with a "Trace" default button, no label, truncated placeholder.
4. Matching features: mock "Matches:" followed by 40 px pill chips (best match ink-filled); real shows a 28-row bullet list, and, after a query, the chips land inside the header (P0-1).
5. Diagram placement: mock shows the diagram on the index in a white bordered card (12 px radius) with a toolbar; real index has no diagram, it is on the feature page only, with no card, no toolbar.
6. Diagram size: mock 1000x744 at 1:1, horizontally scrollable, 13 px text; real 2984x808 viewBox shrunk to 636 px (1440) and 278 px (390), text unreadable.
7. Diagram boxes: mock uses kind labels (`SCREEN · BROWSER`, `API · RENDER`, `SERVICE · RENDER`, `TABLE · NEON`), mono names, white boxes with a 2 px accent border on the focal one and a tinted table; real boxes are tiny with the runtime as a small badge, `font` unreadable.
8. Edge style: mock draws one-to-many fan-out as a bus line with arrowheads; real draws many thin crossing lines (visible in `feature-1440.png`: connectors cross the whole width).
9. Second entry point: mock labels it "Second entry point" in mono above the second row; real has none.
10. Side panel: mock is a 280 to 300 px aside at the right; real is a 716 px block under the diagram.
11. Panel header: mock `Selected · service` + 18 px mono name; real kicker `SERVICE` + 17 px bold.
12. Panel summary: mock one sentence; real's is similar but different copy (data), fine.
13. Panel rows: mock hides empties and shows `Runs on Render (web)`, linked file/caller/writes, "8 functions" count; real shows every row including `—`, `0`, `0 change(s)`, and lowercase `render`; `Calls` lists 8 links inline.
14. Panel buttons: mock stacks two 44 px full-width buttons (ink "Open code on GitHub", outlined "Wiki: Sync and reconcile"); real shows two small underlined links ("Wiki").
15. Related block: mock has a "Related" subsection with a setting, "1 finding: …", "History: 6 sprints touched this"; real has no heading and shows counts without links.
16. Link colour: mock links `#2e5aa8` (blue); real links `#bf4520` (accent) everywhere (34 on the index).
17. Chips/tags: mock has none; real index prints bare `FEATURE`/`TABLE` words.
18. Duplicate "Features" list and a text list shown expanded: not in the mock (mock only offers "Open as text list").
19. Footer: mock `develop · 4af9811951e6 · built 2026-12-07 12:29`; real `develop · — · 2026-08-19`.
20. Layout width: mock main is up to 1440 px wide with 40 px padding; real content column is about 716 px, leaving about 400 px unused at 1440 and the sidebar a separate 270 px column (the mock has no sidebar on Trace; SPEC says sidebar is "on pages that have one").
21. Phone: the mock wraps (`flex-wrap`, `flex 1 1 420px`) and the panel stacks; the real page clips the panel's `File` value at 390 and shrinks the diagram to a 278 px strip.

## Recommended order (for phase 2)

1. harden: fix result insertion (P0-1), flag outside the generator.
2. adapt + layout: diagram scroll/min-width and side-by-side panel (P1-1, P1-2).
3. normalize: search field/button and panel buttons (P1-3, P2-1); links to link blue.
4. distill + clarify: index list, duplicate, text list, panel rows, copy (P1-4, P2-2 to P2-4).
5. adapt: touch targets and phone wrapping (P1-5, P2-2).
6. typeset: title (P3-2, shared). Then polish.

Shared-component edits (coordinate with other workers): `diagram_render.py` (also Map/Diagrams), `site/style.css` (h1, `overflow-x:hidden`, main width), `render_site.py` (footer, shell, sidebar), `site/assets/lookout.css` (tokens and the Trace panel block L148-157 which only Trace uses).
