VERDICT: PASS

# B7 Overview review, round 1

Page: `/perf-coach/index.html`, re-rendered with `render_site.py` and measured at 1440 and 390, JS on and off. Board: `Main.dc.html` and SPEC row "Main".

## Checks run

- Detector (`detect.mjs --json` on `site/perf-coach/index.html`): 2 findings, the same two false positives as phase 1 (Geist is the SPEC font; "single font" only sees Geist Mono). The h1 now renders in the serif display face, so the real finding behind it is closed.
- Tests: `pytest tests/test_166 167 168 169 175 188 189 204`: 54 passed. A broad `-k` run stops on `test_109` with `No module named 'requests'`. That is the venv gap pr.md already states, not caused by this change.
- No JS: no horizontal scroll (scrollWidth 1440 and 390). Every section is present (Start here, How it runs, Main features, Data sources, and the empty Recent changes line). The sidebar becomes plain `<details>` and nothing is lost.
- Scroll width JS on: 1440 and 390, no overflow.
- Keyboard: Tab order is brand, switcher, 8 nav links, search, Resync, then sidebar tabs and tree. Focus shows a 2 px solid outline on every stop except the search input (`outline: none`). That is the shared P3-5 and is out of scope for B7.
- Copy: the diff has no em dashes in added lines (two were removed). There is no side-stripe, gradient text or glass. No new animation, so reduced-motion is not affected.
- pr.md claims checked against the render: they hold. The h1 is serif, the Start here panel is a 2-column grid, and the surfaces are white with solid borders. How it runs shows four equal boxes in one row at 1440, with a back arrow on the last and no arrows on the phone. Feature cards hide repeated summaries and clamp long ones. The "Open Resync" links, the muted empty line, the `--ok` dots and the folded "Latest situation" link are all there.

## Phase 1 P0/P1

| Issue | Result |
|---|---|
| P1-1 hierarchy | Fixed, as in the shots. |
| P1-2 surfaces | Fixed. |
| P1-3 touch targets | Mostly fixed. Content links now measure 46 px high (Wiki, Trace). "Open Resync" measures 43 px high (1 px short). The commit sha link measures 54x17 and was not fixed (D1). The shared sidebar rows are out of scope, as recorded. |
| P1-4 phone first screen | The content is now first on the phone, from A3. The sidebar sits below it. |
| P1-5 data-source actions | Partly fixed, with the reason recorded in pr.md (no target for "Create it" or "See run log"). |

## Defects (none blocking)

- D1 (P2) `.ph-chip a` sha link ("62c92d8", last-change chip): 54x17 px at both widths. It was listed in P1-3 and pr.md does not name it as left over. The chip around it is tall enough, but the link itself is not a 44 px target.
- D2 (P3) `#data-sources a` "Open Resync": 91x43 (1440) and 79x43 (390). It misses 44 px by 1 px.
- D3 (P3) Wiki links at 1440 are 39 px wide. They are 46 px high, so this is acceptable.
- D4 (P3) Feature cards with no summary (Activity sync, Week board, Coach week import) leave a blank band between title and links. It is visible in the shots and the grid is uneven. The mock keeps one line per card.
- D5 (P3) The sidebar tab tray is still pink, and the footer sha is still a dash. Both are recorded as shared or data issues.
- D6 (P3) `.shell` search input has `outline: none` and the focus cue is not visible in the measurement. This is shared and pre-existing.

## Scores

- Critique: 32 / 40 (was 26). Hierarchy and surfaces are strong. Recovery in Data sources and the empty feature cards cost the most.
- Audit: 16 / 20 (was 14). Accessibility 3, Performance 3, Responsive 4, Theming 3, Anti-patterns 3.

No regressions found: no horizontal scroll, no content lost without JS, tests pass.
