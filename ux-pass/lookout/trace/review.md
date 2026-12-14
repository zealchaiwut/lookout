VERDICT: PASS

# Trace (B2) review, round 1

Re-measured on the worktree at http://127.0.0.1:9261 after `render_site.py`. Pages: `/perf-coach/trace/index.html` and `activity-sync-and-reconcile.html`, at 1440 and 390, JS on and the no-JS index at 390. I did not re-view a no-JS screenshot of the feature page. The page content is in static HTML, and the code and CSS diff show no JS-only content.

## Checks
- **Detector** (`detect.mjs`, both pages): only the false positives from phase 1 remain (overused-font Geist, single-font misread, numbered-section-markers advisory). em-dash-overuse is gone.
- **Tests**: `pytest -k "trace or 207 or 208 or 209 or 210 or 211 or 212 or site_crawl"` gives 136 passed, 2 skipped, 0 failed. The pr.md claim holds.
- **Page overflow**: scrollWidth is 1440 and 390 on both pages, so no horizontal page overflow. The File path wraps at 390 (shown in the screenshot).
- **Diff hygiene**: no side stripes, gradients or glass in the commit. The only em dashes in the diff are removals. A reduced-motion rule is present.
- **Touch targets**:
  - 390 index: only the search input is under 44px high, at 23px. That is the inner `<input>`; the wrapper is about 48px tall and the whole field is the hit area. The submit button is 44px or more. Chips are 40px high (`.chip`, 1440).
  - 390 feature: only the "Open as text list" summary is under 44px, at 42px (borderline). Panel buttons are full width.
  - 1440 feature: the "← Trace" link is 19px high, and the panel "Called by/Calls" inline links are 18px high. These are inline text links in a dense list. Only a minor miss at desktop.
- **Diagram node links**: 220x48 and 220x60 at natural size inside the scroll container. They are readable and large enough, so the phase 1 P1-1 and P1-5 SVG target problem is fixed.
- **Keyboard**: tabbing reaches the shell controls with a 2px solid outline, then the Trace field, whose wrapper ring is 3px. The 14-tab probe stopped inside the shell and sidebar, so I did not verify the focus ring on diagram nodes by key. The CSS adds a `:focus-visible` rule for `.node-link`.
- **Contrast**: the phase 1 token numbers still hold (ink 11.8, muted 6.1, link blue 6.1, accent 4.7). Nothing new on the page uses `--soft`. No new colours were added.

## P0/P1 status against ux-pass/lookout/trace/report.md
| Issue | Status |
|---|---|
| P0-1 results injected into the header | **Unfixed, recorded reason.** With `?q=duplicate+activity+after+sync` the header is 216px high (68px normal). The cause is `serve_site.py` `replace("</form>")`, which the brief says is not approved. pr.md "Needs a decision" records it. This is not a regression. |
| P1-1 diagram unreadable | Fixed. Natural-size SVG in a scroll container, toolbar with "12 nodes", hint and Text list. |
| P1-2 panel below the diagram | Fixed. The panel sits beside the diagram at 1440 (about 280px) and stacks at 390. |
| P1-3 search field and button | Fixed. The field is 48px with a visible "Symptom" label, an ink border and a readable placeholder at 1440. The ink "Trace" button is 44px or more. |
| P1-4 index list | Fixed. The duplicate list and tables list are gone. "Most traced" rows are followed by pill chips, with no JS needed. |
| P1-5 touch and phone | Mostly fixed (see Touch targets). The remaining small targets are noted as defects. |
| P2-1 to P2-5 | Fixed or reduced: stacked `.btn` buttons ("Wiki: Activity sync and reconcile"), filler rows removed, path wrap, toolbar, hint copy. |

## Defects (none block PASS)
1. **D1 (P2, shared diagram).** `.trace-diagram` viewport is tall and mostly empty. At 1440 the card is about 950px high with 2 of 12 nodes visible in the first screen, and at 390 about 740px high. Sideways scrolling is needed to see the graph, and no scroll cue is visible besides the hint text. The cause is the shared `diagram_render.py` natural width and fixed height, which is recorded in pr.md "Not fixed". Selector: `.trace-diagram`.
2. **D2 (P3).** Inline links in the panel `dd` ("Calls", "Called by") are 18px high at 1440, and `← Trace` is 19px. Pad the `a` block or `.tp dd a` min-height to about 32px or more.
3. **D3 (P3).** The 390 index search input is 23px high on its own (the wrapper is 48px). Not a real failure, but the label is not a tap target. Make the label wrap the input, or let the wrapper focus the input on click.
4. **D4 (P3, shared).** The footer stamp is `develop · 2026-08-19` with no sha, h1 is not mock-sized on other pages, and the no-JS 390 index shows the sidebar as unstyled stacked text below the content. These are shared shell items, out of scope per pr.md.
5. **D5 (P3).** The index "Most traced" rows are about 54px apart with a lot of air. Fine, but the "nodes" mono label wraps on 390 ("21 / nodes") for two long titles. Add `white-space: nowrap` to the count.

## Scores
- **Critique: 29/40** (phase 1: 20; pr.md estimate 28). Visibility 3, match 3, control 3, consistency 3, error prevention 3, recognition 3, flexibility 3, aesthetic 3, error recovery 2 (P0-1 still lands the empty state and results in the header), help 3.
- **Audit: 15/20.** A11y 3, performance 3, responsive 3, theming 3, anti-patterns 3. Capped by D1 and D2.

The pr.md claims match what I measured. No regression found.
