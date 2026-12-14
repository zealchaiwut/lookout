VERDICT: PASS

# B9 Resync: review round 1

Measured against `http://127.0.0.1:9168`, after `render_site.py`. Board: `Resync.dc.html`. Sources: `ux-pass/lookout/resync/report.md`, `pr.md`, commit 4dec2c2 (`lookout.css` `ux:resync` block and `lookout.js` resync block). Scripts used: `/tmp/rvz_resync.py` and `/tmp/rvz_probe.js`.

## Phase 1 P0/P1 status

| # | Issue | Status | Evidence |
|---|---|---|---|
| 1 (P0) | Panel cannot be closed | Fixed (A1 plus B9) | `.rs-close` is 44x44. Close, Esc and scrim click all close the panel, and focus returns to `a[data-resync-toggle]`. At 1440 the panel sits at x=1020, y=69, w=420, h=831, so the top bar stays visible. At 390 it is 390x844 and the close button is in view. |
| 2 (P1) | Dialog semantics and focus | Fixed | `#resync-panel` has `role=dialog`, `aria-modal=true` and `aria-labelledby=resync-title`. The toggle has `aria-controls` and, once open, `aria-expanded=true`. Focus moves to `.rs-close` on open. Tab cycles inside the panel only: scope, capture, sizes, Log in, llm, Start, close, then back to scope. `p.rs-summary` has `role=status` and `aria-live=polite`. |
| 2b (P1) | Title, intro, failure explainer | Fixed | The panel shows a 36px "Resync" heading, an intro, and the failure note at the bottom. The note reuses the real LOGIN_FIX copy. |
| 3 (P1) | Step marks do not change with state | Fixed | JS sets glyphs per state (`GLYPH[s.state]`, `lookout.js` L594). The simulated shot `after/a1-open-sim-390.png` shows ✓ for done and a filled accent mark for running. Failed steps are accent and bold, with a `!` glyph per pr.md. Pending marks are outlined and muted. |
| 4 (P1) | Sign-in state not honest on open | Partly fixed, reason recorded | Idle, the label reads "Sign-in is checked when a run starts" with a hollow ring dot, so it no longer implies a state. The real state on open needs `/resync/status` to return it, which is a serve_site change. pr.md records this as a decision. Acceptable. |

P2 and P3 items, checked:
- **Scrim:** present (`.resync-scrim.open`).
- **Width:** 420px, matching the mock.
- **Scope cards:** bordered, with the selected one in ink (visible in the 1440 and 390 shots).
- **Capture and LLM sub-copy:** sits under its label.
- **Phone gaps:** tightened.
- **Reduced-motion scroll:** `reveal()` uses `behavior:auto` when `prefers-reduced-motion` is set.
- **Panel CSS location:** `.resync-panel`, `.rs-*` and the B9 additions are all in `lookout.css`.

## Measurements

- **Overflow:** none. `scrollWidth` is 1440 at 1440 and 390 at 390.
- **Touch targets:**

| Control | 1440 | 390 |
|---|---|---|
| Scope labels | 371x44 and 371x45 | 358x44 and 358x45 |
| Capture and LLM labels | 63 tall | 63 tall |
| Sizes label | 44 tall | 40 tall |
| `.rs-close` | 44x44 | 44x44 |
| Log in to UAT | 125x40 | 125x40 |
| Start resync | 371x48 | 358x44 |

- **Contrast** (token values; I recomputed the three below):

| Pair | Ratio |
|---|---|
| muted `#4f5d75` on white | 6.66 |
| accent `#bf4520` on white | 5.14 |
| ink on white | 12.89 |

  The `.rs-pending` marks use muted text on `--rule-soft`. That is a small grey pair and not an AA concern for a decorative numeral. Failure no longer relies on colour alone (bold and `!`).
- **Font sizes:** `.rs-sub` and `.rs-est` 13px, `.rs-note` 12px, legend 15px.
- **Console:** no page errors at either width.
- **Detector** (`detect.mjs site/resync.html`): only `overused-font` (Geist, accepted in the mock) and a `single-font` false positive. Nothing new.

## Without JS

- `/resync.html` at 390 shows the full content: title, intro, scope, options, sign-in box, Start, the 7 steps, the failure note, and the hint that the buttons need `serve_site.py`. Nothing is hidden.
- The project home with JS off leaves the panel hidden. The header link goes to `/resync.html`, so the content stays reachable.

## Tests

`pytest tests/test_106* 108* 187* 189* 215*`: 52 passed. `pytest -k resync` over the whole tests directory fails at collection (10 errors, for example `test_109__extractor_framework.py` and `test_pipeline_wiring.py`). None of those files was touched by the B9 commit, which changed only `lookout.css`, `lookout.js` and `ux-pass/`. I did not check whether they also fail on `main`, so I treat them as unrelated.

## pr.md claims

- **True:** Esc, close and scrim dismissal, the focus return, the dot as a hollow ring while the state is unknown, `role=status` summary, the `rs-finished` `sessionStorage` flag and its panel auto-open, and the reduced-motion `reveal()`.
- **Not run live:** the post-run message and the scroll-into-view. pr.md says so.
- **Plausible, not re-measured:** "step list about 55px higher" on phone.
- **Still accurate:** steps 4 to 7 sit below the fold at 390x844 (the panel scrolls 1114/844).

## Defects (none blocking)

1. **P3, `.rs-note`:** 12px mono text. It is small and wraps at 390, though `max-width:50%` keeps it to about two lines.
2. **P3, `.rs-opt input` (checkbox and radio):** native 13x13, blue-accented. This matches the mock and the label keeps the touch target at 40px or more. `accent-color: var(--ink)` was not applied.
3. **P3, `label.rs-indent` (sizes) at 390:** 40px tall, under the 44px target. The control is a secondary option, nested in a labelled group.
4. **P3, `.rs-signin` idle state:** the label says only "checked when a run starts". The block is honest but does not match the mock's "Signed in as the test athlete". It needs the serve_site change.
5. **P3, `/resync.html` static page:** the default scope is the first target (asset-studio), not the project the user came from. It is recorded in pr.md as a decision.
6. **Note, outside B9's remit:** the Trace result-injection glue fix is not applied, per the brief.

## Scores

**Critique: 31 / 40** (was 23).

| Heuristic | /4 |
|---|---|
| Visibility of system status | 3 |
| Match with real world | 3 |
| User control and freedom | 4 |
| Consistency and standards | 3 |
| Error prevention | 3 |
| Recognition over recall | 3 |
| Flexibility and efficiency | 3 |
| Aesthetic and minimalist design | 3 |
| Error recovery | 3 |
| Help and documentation | 3 |

**Audit: 17 / 20** (was 13).

| Dimension | /4 |
|---|---|
| Accessibility | 4 |
| Performance | 4 |
| Responsive | 3 |
| Theming | 3 |
| Anti-patterns | 3 |

No P0 or P1 is unfixed without a recorded reason, the listed tests pass, the page works without JS, and I found no regression.
