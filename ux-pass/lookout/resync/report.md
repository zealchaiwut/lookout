# Resync panel (slug: resync): Phase 1 diagnosis

Page: slide-over `#resync-panel` on every project page (opened by `a[data-resync-toggle]`), no-JS fallback `/resync.html`. Served at `http://127.0.0.1:9150/perf-coach/index.html`. Mock: `docs/design/ui-v2/Resync.dc.html`, SPEC row "Resync".
Register: product (operator tool). Read-only pass: no code changed. Helper scripts written only here: `measure.py` (Playwright, reproducible).

Sources: `render_site.py` `_resync_forms` L1402-1437, panel mount L1486-1487, `render_resync_page_body` L1505-1509, panel/step CSS (inline shell CSS, not in lookout.css) L1575-1607, `site/assets/lookout.js` toggle L36-43 and run logic L538-615, `resync.py` STEPS/estimate/LOGIN_FIX, `site/assets/lookout.css` tokens and `.btn` L86-92.

Screenshots (all in `ux-pass/lookout/resync/shots/`):
`panel-1440.png`, `panel-1440-scrolled.png`, `panel-1440-states-sim.png`, `panel-390.png`, `panel-390-scrolled.png`, `panel-390-states-sim.png`, `home-closed-{1440,390}.png`, `nojs-page-{1440,390}.png`, `nojs-home-{1440,390}.png`, `mock-{1440,390}.png`. The "states-sim" shots set step classes by hand (done/running/failed/needs_login) because I did not click Start resync (it changes the vault).

## Scores

### Critique: 23 / 40

| # | Heuristic | /4 | Note |
|---|---|---|---|
| 1 | Visibility of system status | 2 | Step list with per-step note is good, but the mark stays a number in every state (JS `paint` only changes the class), nothing announced, no overall "step 3 of 7", sign-in state reads a generic "Sign-in state" until a run is polled. |
| 2 | Match with real world | 3 | Plain words ("Pull latest code"). Lowercase project slug, "Mac" vs mock "Mac mini". |
| 3 | User control and freedom | 1 | No close button, no Esc, no scrim click; at 1440 the panel covers the Resync toggle (panel x=920-1440, toggle is under it), at 390 it covers the whole screen. Only exit is a page reload. |
| 4 | Consistency and standards | 3 | Reuses `.btn`, tokens, same step-mark language as the mock. Scope options are bare radios, not the mock's bordered cards. |
| 5 | Error prevention | 3 | Capture off disables nothing visible, but "All 5 projects about 10 min" vs the cheap default is clear. Log in is a submit button inside the run form (works only because JS intercepts via `formaction`). |
| 6 | Recognition over recall | 3 | Everything visible. The failure explanation ("If a step fails the rest still runs...") the mock shows is absent, so the user must recall where failures go. |
| 7 | Flexibility and efficiency | 2 | Capture now link pre-ticks the box (good). No keyboard dismiss, no focus move into the panel; first Tab after open lands on the first radio only by DOM order from the toggle. |
| 8 | Aesthetic and minimalist design | 3 | Calm, consistent. Title and intro are missing so the panel opens straight into a legend with no anchor. Hint sentence is buried at the bottom (L1487). |
| 9 | Error recovery | 2 | Failure only shows as an accent ring plus short note; the LOGIN_FIX copy is a note in a 12px mono column that wraps to 2 lines at 390 (see states-sim shot). No page reload on failure so it is visible, but the explanatory box is missing. |
| 10 | Help and documentation | 2 | Sub-labels explain options well; nothing explains what "failed" will look like or where to look. |

Total 23 (poor to acceptable). Strengths: option sub-copy, estimates, 44 px rows, no JS needed for the fallback page.

### Audit: 13 / 20

| Dimension | /4 | Basis |
|---|---|---|
| Accessibility | 1 | No `role="dialog"`/`aria-modal`/`aria-label` on `#resync-panel` (measured: all null), no `aria-expanded` on the toggle, no focus move, no Esc, no focus trap or return, no `aria-live` region for progress (measured: none). Progress state conveyed by colour plus a note that is empty for pending. Contrast itself passes (below). |
| Performance | 4 | Panel is static markup, ~1 KB of JS, poll 1 s only while running; nothing to fix. Panel is `display:none` when closed (no layout cost). |
| Responsive design | 3 | No horizontal overflow (scrollWidth 390/1440). Touch rows 44 px, Start 48 px. Panel full width on phone. Loses: no way out on phone, 521 px of progress sits below the fold during a run (panel scroll 1078 of 844), header 221 px tall on phone. |
| Theming | 3 | All colours via tokens, dark variants exist (muted 5.97:1, accent mark 6.74:1). But the panel and step CSS are inline in `render_site.py` L1575-1607 instead of `lookout.css`, which declares itself the home of shared components; `--rule` (1.37:1) used for the panel and sign-in border is decorative only. |
| Anti-patterns | 2 | detect.mjs on `site/resync.html`: overused-font (Geist, matches the mock, accepted) and single-font false positive. Manual: native 13x13 controls un-styled (default blue accent on checkboxes clashing with the ink/accent palette: visible in every shot), `.resync-hint` placed after the form. |

Measured contrast (real tokens): muted `#4f5d75` on `#fff` 6.66; white on accent `#bf4520` (running mark) 5.14; accent text on `#fff` 5.14; muted on mark grey `#d9dce3` 4.85; ink on `#fff` 12.89; dark muted/paper-2 5.97. All pass AA for text. Non-text: input borders `--rule-solid` vs white 1.59, `--rule` 1.37 (below 3:1; the 13 px native controls draw their own borders so the form is still usable).

Measured targets (1440 and 390): scope labels 463x44 / 333x44, capture and LLM labels 47 / 70 high, Log in 407x44 / 277x44, Start 463x48 / 333x48; native inputs 13x13 (label wraps them, so the effective target is OK). Fonts: legend 15, label 15, sub 13, est 13, note 12 mono, hint 13, `.btn` 14 (mock Start is 16).

## Issues

### P0

**1. The panel cannot be closed; on phone it traps the user.**
- Evidence: no close control anywhere in `_resync_forms` or L1486; `lookout.js` L37-43 only toggles on the header link; Esc leaves `open` true (tested). At 1440 the fixed panel (`.resync-panel` L1580, right:0, top:0, width 520) sits over the top bar's Resync button (x≈1330) so the toggle is unreachable; at 390 it is `width:min(520px,100%)` = full screen, so the header is fully covered. Only a reload exits.
- Mock: `×` close button 44x44 top right, top bar stays visible, scrim over the rest.
- Command: `harden` (dismiss: ×, Esc, scrim click, return focus to the toggle) with `normalize` for the layout.
- Scope: shared component, `render_site.py` (markup L1486, CSS L1580) and `site/assets/lookout.js` L36-43. Same panel on every page.
- Shots: `shots/panel-390.png`, `shots/panel-1440.png`.

### P1

**2. Panel semantics and focus are missing.**
- Evidence: `#resync-panel` has no `role`, `aria-modal`, label or heading (measured null, no `h1`); toggle has no `aria-expanded`/`aria-controls`; no focus move on open (first Tab goes to the radio after reading from the toggle in DOM order, not guaranteed to land in the panel); progress `ol` has no live region.
- Command: `harden`; copy-free fix (role=dialog, aria-labelledby the new title, aria-expanded, `role="status"` for the running note).
- Scope: shared, `render_site.py` L1486, `lookout.js` L37-43 and `paint` L546-553.
- Shot: `shots/panel-1440.png`.

**2b. Missing title, intro and failure explainer.**
- Evidence: the panel starts at the "What to resync" legend; the mock has the 36 px Instrument Serif "Resync" heading, a 14 px intro, and a bottom note ("If a step fails, the rest still runs. The project home shows what failed and how to fix it..."). Here the intro sits as a 13 px hint after the step list (L1487), and the failure note does not exist.
- Command: `clarify` (copy and placement), `typeset` for the heading.
- Scope: page-panel markup; shared in the sense that it lives in `render_shell_header` L1486-1487; reuse `.page-title` from lookout.css L77 (40 px; mock 36 px).
- Shot: `shots/panel-1440.png` vs `shots/mock-1440.png`.

**3. Step marks do not change with state, and failure is hard to read.**
- Evidence: `lookout.js` L546-553 sets only `className` and the note. Done is a dark circle still showing "3", not the mock's ✓; running is an orange circle with the number, not the mock's •. States-sim shot: failed/needs_login are a hollow accent ring with the number; failure text is 12 px mono in accent, wrapping to two lines at 390 ("UAT session expired"). No overall progress.
- Command: `clarify` (mark glyphs ✓ / • / ! plus note), `harden` (colour is not the only cue; pending notes are empty).
- Scope: JS in `lookout.js` L538-560, CSS `render_site.py` L1599-1604. Shared by the form, no other page.
- Shot: `shots/panel-390-states-sim.png`, `shots/panel-1440-states-sim.png`.

**4. Sign-in state block is generic and not honest until a run polls.**
- Evidence: markup L1425 renders a static "Sign-in state" bold label (no status dot, no "Signed in as the test athlete"); `data-signin-label` is only updated inside `paint` from `/resync/status` after the first status fetch (L577-581 runs it only if a run is in progress, `if (st.running)`), so on an idle panel the label never updates.
- Mock: green dot 10 px (`--ok` is available) with "Signed in as the test athlete", and the text mentions the 3-day expiry.
- Command: `clarify`, `harden` (state must show on open, not only while running).
- Scope: page-panel markup `render_site.py` L1425 and `lookout.js` L577-581. Needs the existing `signin` field already returned by `/resync/status` (no new data source).
- Shot: `shots/panel-1440.png`.

### P2

**5. No scrim and the panel covers the top bar (layout differs from the mock).**
- Evidence: mock keeps the 72 px top bar and puts the panel in the area below, with `rgba(45,49,66,.28)` over the page. Real: `position:fixed; top:0; bottom:0`, no scrim, page content stays fully interactive behind the 520 px panel (L1580). Width 520 vs mock 420 (flex-basis 420, max 520).
- Command: `normalize` (toward the mock), `adapt`.
- Scope: shared, `render_site.py` L1580-1584.
- Shot: `shots/panel-1440.png`, `shots/mock-1440.png`.

**6. Scope options are bare radios, not the mock's bordered rows.**
- Evidence: `.rs-opt` has no border or padding; mock rows are 44 px with 1.5 px ink border on the selected one, 1 px `--rule-solid` on the other, 8 px radius, 12 px padding. Rows also show `min-height:44px` with `align-items:flex-start`, so the text rides high in the box (radio and label baseline: label text at y=70, radio y=68 in the shot) rather than centred as in the mock.
- Command: `normalize`.
- Scope: panel CSS, `render_site.py` L1588 (`.rs-opt` is shared by scope and option rows; scope needs a modifier).
- Shot: `shots/panel-1440.png`.

**7. Checkbox/radio controls are native 13x13 with a default blue.**
- Evidence: every shot shows browser-blue checks against the ink/accent palette; the mock also uses native controls (so this matches the mock), but 13 px is small for a phone-used tool. The label wrapper keeps the target at 44+ px, so the cost is visual only.
- Command: `colorize` (`accent-color: var(--ink)` is a one-liner, no new widget) and `quieter`.
- Scope: shared panel CSS.
- Shot: `shots/panel-390.png`.

**8. On phone the progress list sits below the fold during a run.**
- Evidence: panel scroll 1078 px in an 844 px viewport; Start button ends at y≈673, steps 4-7 below (see `panel-390.png`). During a run, the user presses Start and sees steps 1-3 only; the panel does not scroll to the running step.
- Command: `adapt`, `distill` (reduce gaps: `.rs-form` 18 px, legend margin 8, fieldset gap 8 add ~60 px; the "Desktop and phone sizes" row has 44 px min-height plus 26 px indent gap).
- Scope: panel CSS; page-only behaviour in `lookout.js`.
- Shot: `shots/panel-390.png`, `shots/panel-390-scrolled.png`.

**9. Spacing and alignment defects inside the panel.**
- Evidence (from `panel-1440.png`): legend-to-first-row gap makes "perf-coach only" and "All 5 projects" 52 px apart (44 px min-height + 8 gap) with text not centred in the row; "Desktop and phone sizes" has 26 px left padding but the sign-in box has 26 px margin plus a 14 px inner padding so the button edge no longer lines up with the Start button; Log in button spans the whole box (407 px) while the mock is auto width with a 40 px height (here 44).
- Command: `normalize`.
- Scope: panel CSS `render_site.py` L1585-1594.
- Shot: `shots/panel-1440.png`.

### P3

**10. Copy.**
- Project name is lowercase ("perf-coach only"; mock "Perf-coach only"); "Mac" vs "Mac mini"; "Sign in, then close it" vs real "Log in there, then close it" (mixes sign in / log in in the same block; pick one); the "UAT" and `LOOKOUT_UAT_TOKEN` terms are fine for this operator. "All 5 projects about 10 min": the mock says 8; `resync.estimate` is `2 x n`, so the app value is the real one and the mock's 8 is placeholder.
- Command: `clarify`. Page-only (`render_site.py` L1414-1432).

**11. Panel CSS lives inline in `render_site.py`, not in `lookout.css`.**
- Evidence: L1575-1607 hold all `.rs-*` and `.resync-panel` rules; `lookout.css` L1-98 holds only tokens and base components. Not a defect for users, but it blocks sharing with the no-JS page and complicates dark/phone tuning.
- Command: `normalize`. Shared: `render_site.py` to `site/assets/lookout.css`.

**12. Focus styling and motion.**
- Evidence: no `:focus-visible` rule for `.rs-*`, `.shell-resync` or `.btn` (only `.card`, L1277); search input has `outline:none`. Panel has no entrance transition (appears instantly), and no `prefers-reduced-motion` handling is needed today. Page reload at success (`lookout.js` L568) closes the panel silently, so the user never sees "done".
- Command: `harden` for focus; `animate` only if the panel slide-in is added (a reason: it explains where the panel came from); `clarify` for the post-run state (success is lost on `location.assign`).
- Shared.

**No-JS check.** `shots/nojs-home-390.png`: with JS off the `#resync-panel` is `display:none` (the class `open` is JS-only) and the header link goes to `/resync.html`. `shots/nojs-page-390.png` shows the full form (scope, options, steps) with the hint "These buttons work when the site is served with serve_site.py ..." and the page works. Gap: on the static page the title is plain h1 (OK) but the project in the heading is `asset-studio` (the first target), while the user came from perf-coach, so the default scope can be the wrong project. Command: `harden`; page-only, `render_site.py` L1960-1966 (`render_resync_page_body(targets[0] ...)`).

## Differences from the mock (Resync.dc.html)

1. No scrim; panel is `top:0` and covers the top bar (mock: top bar visible, 28% ink scrim).
2. Panel width 520 px; mock 420 px at 1440 (flex 1 1 420, max 520).
3. No "Resync" heading (36 px Instrument Serif) and the intro is a 13 px hint under the steps (mock: 14 px under the heading).
4. No `×` close button (44x44, top right).
5. Scope options are plain radio rows; mock has bordered 44 px cards, selected 1.5 px ink border.
6. Project name lowercase "perf-coach only" (mock "Perf-coach only"); the "All 5 projects" estimate is 10 min (mock 8; not copy to match).
7. Capture sub-copy: real "Opens the UAT app in a headless browser" (mock `[UAT url]` is a placeholder, so no change needed).
8. Sign-in block: real is a bare bold "Sign-in state"; mock has a green dot and "Signed in as the test athlete", "(expires in 3 days)", and "Mac mini"; Log in button is full width/44 px high (mock auto width, 40 px).
9. Start button is 14 px (mock 16 px / 600). Label cycle in the mock is Start resync / Running... / Run again; real matches this.
10. Step marks: mock shows ✓ when done and • when running; real keeps the step number.
11. Failure explainer box (`#fdf6f3`, border `#f3dcd2`, 13 px) at the bottom of the mock is missing.
12. Mock fieldset "Options" rows: the "Desktop and phone sizes" row is 15 px with a 26 px indent (matches); the LLM row matches.
13. Step note wording: mock "22 shots, 2 changed" / "14 of 22 shots" (real emits "{done} of {total} shots"; the "N changed" part is not produced, a data matter, not to be invented).
14. Real header (top bar) is 69 px at 1440 vs mock 72, 221 px on phone; the mock has no phone board for this panel (mock-390 is the same layout compressed).
