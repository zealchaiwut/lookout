VERDICT: FAIL

# Screens (B4) review, round 1

Method: the live page (empty state, no capture in the vault) and a populated fixture. I rebuilt the fixture from the current `screens_page.build()` into /tmp, because the fixture in the repo is stale. I measured with Playwright at 1440 and 390, JS on and off. I tabbed through the controls, checked dark-mode computed colours, and ran the detector and the tests.

## Defect (blocks PASS)

**D1. The phone Desktop/Phone switch is still 38px high, and pr.md says 44px (P1-4 only partly fixed, with a false claim).**
- Selector: `.sc-seg button`.
- Evidence: at 390, `Desktop` is 174x38 and `Phone` is 174x38. pr.md says "At 720px and below the viewport switch is full width with 44px buttons". Width is full as claimed; height is not.
- Cause: `screens_page.py:28` sets `.sc-seg button { min-height: 38px }` in the inline page CSS, and it wins over the `@media (max-width:720px) .sc-seg button { min-height:44px }` rule at `site/assets/lookout.css:313`. The inline block comes later in the cascade at equal specificity.
- Fix: raise the specificity of the media rule (for example `.sc-bar .sc-seg button`), or move the 44px rule into the generator CSS.
- Also on the phone: "How capture works" is a 21px-high link (324x21). `.sc-missing a` is not covered by the `.sc-links a` rule. pr.md does not record this.

## Verified OK

- P1-1 (no-JS dead controls): with JS off, `[data-sc-js]` (switch and filters) have `offsetParent` null, so they are not rendered. Both grids show, each under a "Desktop" or "Phone" heading. With JS on, the headings are hidden and the controls are visible. The live page has no controls and shows the empty state, as expected.
- P1-2 (Before/after link): in the fixture, the link appears only in the Desktop grid. Both `#cmp-training-log` and `#cmp-training-plan` resolve to elements. The `/settings` case is handled by `has_cmp`.
- P1-3 (dark mode): the page CSS has no hard-coded hex values left. Dark computed values are text `230,230,234` on `30,30,36` for the switch, chip and box, and badge `240,160,136` on `58,38,32`. All are readable. I did not render the `.sc-chip.ok` signed-in chip, which needs a uat sign-in state.
  - Minor: the active switch button (`--paper-2` `#1e1e24`) on the track (`--rule-soft` `#26262e`) has almost no fill difference in dark mode. Only the 600 weight marks it.
- P2-6: `aria-pressed` toggles. Phone gives `['false','true']` and the grids toggle. The `data-sc-none` message and the `disabled` rule on zero-count filters are in the code. In the fixture all counts are above 0, so the disabled branch was not exercised. The "No screens match this filter" message did not show for the Not-captured filter, because the missing card also exists in the phone grid. That behaviour is correct.
- Keyboard: Tab order is Desktop, Phone, Capture now, the three filters, then card links, with a 2px solid focus outline on every control. No horizontal overflow at either width (scrollWidth 1440 and 390).
- Sprint-35 pieces are intact: the h1 is 44px at 1440 and 34px at 390 (`.page-title`), the chips are shared, and `.sc-grid` is capped at 1360px. At 1440 the grid shows 3 columns.
- Detector: only `overused-font` (Geist) and `single-font`. Both come from the design system and are the same as before. Nothing real.
- Tests: `pytest -q tests -x -k "screens or 207 or 208 or 209 or 210 or 211 or 212 or site_crawl"` gave 63 passed, 2 skipped. No new failures.
- pr.md claims P2-3, P2-5, P2-7 and P2-2 check out in the code and the render: the steps are left-aligned, there is no "Source · UAT" chip without a `base_url`, "Plans › Detail" shows, the example label shows, and images carry `loading="lazy"`, `decoding` and `width`/`height`.

## Recorded, not blocking

- Desktop 1440 targets under 44px, as recorded in pr.md: Desktop/Phone 38px, filters and Capture now 40px (the mock's pills are 40px), `Before / after` and `Diagram` links 32px. The "How capture works" link is 21px at both widths and is not recorded.
- Not fixed, with reasons in pr.md: P2-4, P3-1, P3-2, and mock differences 4, 8, 10 and 11.
- The Trace result-injection glue is not touched.

## Scores

- Critique: 29/40. Heuristics 1 and 3 improved (aria-pressed, zero-result message, no dead controls). Heuristic 4 stays at 2 because of the own `.sc-*` chips and boxes. Heuristic 7 stays at 2.
- Audit: 15/20. Accessibility 2 or 3, dragged down by D1 and by the 32px and 21px links. Performance 4, theming 3, responsive 2 or 3, anti-patterns 3.
