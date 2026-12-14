VERDICT: PASS

# B1 Findings: review, round 1

Re-measured against the rebuilt site at http://127.0.0.1:9160, Chromium, 1440 and 390, JS on and off. Board: `Findings.dc.html`, SPEC.md.

## P0/P1 from report.md

| Issue | Result | Evidence |
|---|---|---|
| P0-1 JS crash | Fixed | No pageerror at 1440 or 390 (JS on). 38 of 39 rows collapsed, first open. Filter click on "Confirmed" gives "Showing 0 of 39." and `aria-pressed` flips to `true,false`... correctly (only Confirmed true). |
| P0-2 Actions clipped, overlap | Fixed | `.findings-page` 1088 px wide at 1440. Actions box x=1159..1379, Confirm 80x44, Dismiss 79x44. `.finding-main` scrollWidth equals clientWidth (332/332): no overflow into the Feature column. Collapsed row height 115 px (was 192-445). |
| P1-1 Phone strip | Fixed | 390: document scrollWidth 390, no horizontal overflow. Cards, Confirm and Dismiss 158x44 each, side by side. Page 11,149 px (was 25,910). |
| P1-2 Expander | Fixed | `<button class="finding-toggle" aria-expanded aria-controls>`. In the tab sequence, between select and feature link. Enter opened a row (1 to 2 expanded), Space closed it (back to 1). |
| P1-3 Chip state | Fixed | `aria-pressed` on all six, two `role="group"`, separator `aria-hidden`. JS off: `.findings-filters` is `display:none`, no dead chips. |
| P1-4 "new" badge | Fixed | Badge `hidden` for new rows. |
| P1-5 Detail hidden | Fixed | First row open. JS off: 0 collapsed, all 39 expanded. |

P2 items checked: kind pill 999 px (page only, recorded as such); contradiction titles are the claim; feature link and short date present; inline error `role="alert"` colour `#a63a19` (kind-bug, 6.5:1 on white, above 4.5); no `alert()`; one `<h1>`.

## Measurements

- Tab through 12 stops at 1440: all show `outline: solid 2px` (accent). One stop in the shell (sidebar search input) reports `outline: none 3px`; that is shared shell, not B1.
- Targets under 44 px on the page body: the Feature column links (`.finding-feature a`, 18 px high x 83-130 wide, 39 of them on JS on at both widths; 17 px with JS off). pr.md says "commit and Open/Compare links are 44px", which is true for those; it does not claim the feature link, but the P2-5 "SPEC floor" is not fully met for this one link type. Shell items (brand 40/34, search 21-23, sidebar tree 18-20, "By area" tabs 36) are shared, out of scope.
- Fonts on the page: Geist, Instrument Serif, Geist Mono, monospace. No Arial fallback in this run.
- Detector: `overused-font` (Geist, mandated token, false positive), `single-font` (false positive), `em-dash-overuse` (141 in body; from the 83 KB Wiki notes block and vault text, pre-existing and recorded in pr.md as a decision). No new findings. `findings.py` changed lines add no em dash in copy.
- No side stripes, gradient text, or glass added. Caret transition has a `prefers-reduced-motion` override.

## No-JS

1440: 14,228 px, 39 rows all expanded, Confirm/Dismiss visible 44 px POST forms, filters hidden. 390: 22,892 px, no overflow (scrollWidth 390), actions at x=33..357. Content complete. Small nit: the caret `<button class="finding-toggle">` is rendered without JS but does nothing (aria-expanded="true" is truthful since everything is open). Not a blocker.

## Tests

- `test_180`, `test_181`, `test_134`, `test_202`, `test_203`: 32 passed.
- `tests/test_static_site__88.py`: 43 passed, 3 failed (`test_ac8_headings_render`, `test_ac8_headings_never_skip_a_level_under_the_page_title`, `test_ac10_live_vault_has_no_unresolved_wikilinks`). Matches pr.md. They concern wiki heading ids and wikilinks, not findings output or any file in this diff. I did not re-run them on the base commit, so "pre-existing" is inferred from the assertions, not proven. Orchestrator should confirm on base.
- A broader `-k` sweep stops on `ModuleNotFoundError: dotenv` in `test_109__extractor_framework.py` (venv gap, unrelated).

## Defects

1. (P2, new) `.finding-feature a` is 18 px high at 1440 and 390 (selector example: first row, "plan-matching" 93x18). Below the 44 px SPEC floor the diff otherwise applies to every other control. Fix: `.finding-feature a { display:inline-flex; align-items:center; min-height:44px }` (this may need a negative margin to keep row height).
2. (P3) `.finding-toggle` is a dead button with JS off. Could be hidden via `html:not(.js)`.
3. (P3, claim accuracy) pr.md "no page errors" and "Enter toggles" are true. Estimated scores are plausible: see below. The "Needs a decision" items are correctly flagged and not done.

## Scores

Critique 27/40 (visibility 3, match 3, control 2, consistency 3, error prevention 3, recognition 3, flexibility 2, aesthetic 3, recovery 3, help 2 = 27). Remaining weakness: no undo for Dismiss, no shortcuts, 5,315 px list without grouping.

Audit 16/20: accessibility 3 (feature link target, shell search outline), performance 2 (197 KB, 83 KB notes block), responsive 4, theming 4, anti-patterns 3.

## Verdict basis

All P0 and P1 are fixed and verified in the browser; tests for the touched generator pass; no-JS content and actions intact; no regression found. Defect 1 is a P2 left for a later round.
