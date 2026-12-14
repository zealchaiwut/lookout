VERDICT: PASS

# B9 Resync review, round 1

Re-measured at http://127.0.0.1:9268 after `render_site.py`, at 1440 and 390, JS on and off. Board: `Resync.dc.html`, SPEC row Resync. Script: `/tmp/rv_b9r1/m.py`. Start resync was not clicked.

## Checks

- **Tests:** `pytest -q tests -k "189 or 207 or 208 or 209 or 210 or 211 or 212 or site_crawl or resync"` gives 59 passed, 2 skipped, as pr.md claims. No new failures.
- **Detector** (`detect.mjs site/resync.html`): 2 findings, `overused-font` (Geist, matches the mock) and the `single-font` false positive. Both were already in Phase 1. Nothing new.
- **P0 #1 (cannot close):** fixed by sprint 35. At 1440 the panel is 520x900 at x=920. Esc closes it (`display:none`) and focus returns to the "Resync" toggle. The × button is 44x44.
- **P1 #2 (semantics and focus):** fixed by sprint 35. Tab goes scope, capture, sizes, Log in, llm, Start, ×, then wraps to scope. It never leaves the panel at either width, so the focus trap works. The `role=status` `aria-live=polite` region is present.
- **P1 #2b (title, intro, failure note):** title and intro are present. `.rs-fail-note` is new in this package and appears in the panel and on the no-JS page. It is 13px ink `#2d3142` on a light accent tint, so contrast is well above 7:1. It is 463x85 at 1440 and 325x104 at 390.
- **P1 #3 (step marks):** sprint 35 covered it, per pr.md. I did not drive a live run, so the glyphs are unverified here.
- **P1 #4 (sign-in honesty):** the idle label now reads "Sign-in state is checked when a run starts" with a grey dot (`rgb(79,93,117)`). The JS maps the server's `state` values `token`, `session` and `needs_login` onto `rs-dot-ok` and `rs-dot-bad`, which matches `capture.signin_state`. `serve_site._status_json` only sets `signin` once a run has started. That limit is recorded in pr.md under "Needs a decision" as a backend change, so it is accepted.
- **P2 #8 (phone progress below the fold):** the step list top is at y=706 of 844 at 390, so steps 1 to 3 are visible. Panel scroll height is 1169/844. Start now calls `scrollIntoView` on the list, but that was not run live.
- **Touch targets:** 390 and 1440 rows are all 44 px or taller, Start is 48, Log in is 44 at 390 and 40 at 1440, and × is 44x44. The 40 px Log in button at 1440 is a pointer layout, and the mock uses 40 there too.
- **Contrast:** muted `#4f5d75` on white is about 6.7:1. Start is white on `#2d3142`, about 12.9:1. The 12px `rs-note` and 13px `rs-sub` text uses muted, which passes AA.
- **Overflow:** `scrollWidth` is 1440 and 390, so there is no horizontal overflow.
- **No JS:** `/resync.html` at both widths shows the title, intro, scope, options, sign-in block, Start, the 7 steps, the failure note and the "work when served with serve_site.py" hint. Nothing is hidden. The page defaults to the first project (asset-studio). pr.md recorded this as not fixed because it is generator logic, so I accept it.
- **JS errors:** none (`pageerror` list empty at both widths).
- **Copy and style:** no em dashes in the added copy. There are no side-stripes, gradient text or glass effects. The only motion added is a `scrollIntoView` without smooth behaviour, so reduced-motion is respected.
- **pr.md claims:** the 28 px step shift and the 1169 px panel height are confirmed. The claim that the JS "was read through, not run" is honest.

## Defects (all minor, none blocking)

1. **P3, `.rs-dot`:** the idle dot is neutral grey (`--muted`), so it reads as a status without saying anything. The text carries the meaning, so this is not a colour-only cue. Optional: hide the dot until the server reports a state.
2. **P3, `.rs-fail-note`:** at 390 it is 104 px tall and sits after the 7 steps, below the fold of the open panel. It is only visible after scrolling, which suits a note. Nothing to do.
3. **P3, unverified:** the running, failed and post-run states ("Done. Reloading..." with the 1.5 s delay, dot colours) were not exercised in a browser by the author or by me. The code was read and the data mapping checked against `capture.py`, and it looks right.

## Scores (re-scored)

- **Critique: 31/40.** Visibility 3, match with real world 3, user control 4, consistency 3, error prevention 3, recognition 3, flexibility 3, aesthetic 3, error recovery 3, help 3. Remaining loss: the sign-in state is not shown on open (backend), and the live states are unverified.
- **Audit: 17/20.** Accessibility 4, performance 4, responsive 3, theming 3, anti-patterns 3.

No P0 or P1 from the Phase 1 report is unfixed without a recorded reason. No test failures, no no-JS breakage, no regression found.
