VERDICT: FAIL

Round 1 review of B1 Findings (`/perf-coach/findings/index.html`). Measured at 1440 and 390, JS on and off, after `render_site.py`. Board: `Findings.dc.html`.

## Why FAIL

Every P0 and P1 from report.md is fixed or was fixed by sprint 35, and the tests pass. Two defects remain: one is a copy regression and one is a pr.md claim that is not true. Both are cheap to fix.

### D1 (regression, copy): contradiction titles name the same file twice
- Selector: `.finding-row[data-kind="Code contradicts doc"] .finding-toggle b`.
- Evidence: the live rows read "race_finish_estimate.py and race_finish_estimate.py disagree" and "muscle_load.py and muscle_load.py disagree". The doc and the code are the same file, so the sentence says nothing. The old title ("<path> says something the code does not do") was at least accurate.
- Source: `findings.py` `_contradiction_finding`: `Path(doc.file).name and Path(code.file).name disagree`.
- Fix: when the names are equal, use one name ("race_finish_estimate.py: comment and code disagree"). Better still, lead with the claim, as the board does ("Docstring and code disagree on which estimate wins"). Check that test_180 does not pin the new wording.

### D2 (false claim in pr.md): the kind pill is not Geist 13/500
- Selector: `.findings-page .kind`, `lookout.css:291`. It uses `font: 500 13px/1.3 var(--font-body, inherit)`.
- Evidence: `--font-body` is not defined anywhere, so `var()` with a fallback of `inherit` makes the whole `font` shorthand invalid and the declaration is dropped. Computed style is 15px, weight 400, Geist. The board uses 13px/500. The radius (999px) and padding did apply.
- Related: `.findings-filters { font-family: var(--font-body, inherit) }` (L286) and `.finding-actions .btn` (L304) have the same flaw. They look right only because the inherited font happens to be Geist.
- Fix: `font-weight: 500; font-size: 13px; line-height: 1.3; font-family: inherit;`.

## Verified

| Check | Result |
|---|---|
| P0-1 JS crash | Gone. No page or console errors at 1440 or 390, JS on or off. |
| P0-2 overlap and clipped actions at 1440 | Fixed. Table 1088 px, no horizontal scroll (scrollWidth 1440). Columns 170/1fr/190/90/220. Confirm x=1159..1247 and Dismiss x=1255..1343, both 44 px high, Geist. |
| P1-1 phone | Fixed. Single column, scrollWidth 390. Confirm 33..191 and Dismiss 199..357, both 44 px, side by side, in view. |
| P1-2 expander | `button.finding-toggle` with `aria-expanded` and `aria-controls`, 47 px high. Click and Enter both toggle and the aria state follows. In the Tab order. Row 1 open, 38 collapsed. |
| P1-3 chips | `role=group` Status and Kind, `aria-pressed` toggles, separator `aria-hidden`. Chips are 44 px. Without JS the bar is `display:0x0`, so there are no dead controls. Filtering works: "Doc out of date" gives Showing 37 of 39 and the kind "Code contradicts doc" gives Showing 2 of 39. The count has `aria-live`. |
| P1-4 "new" pill | 0 badges visible. A badge appears only for Confirmed or Dismissed. |
| P1-5 | First row open with the "Biggest changes since the doc was edited" heading. No JS: all 39 rows open. |
| P2-3 / P2-4 | Feature is a link (39/39). Dates read "5 Aug"; the 2 empty ones read "No date". See D1 for the title problem. |
| P2-5 touch | Confirm, Dismiss, chips, select and toggle are 44 px or more; panel links have `min-height:44px`. |
| P2-6 | The alert is replaced by an inline `role=alert` message. I did not click Confirm or Dismiss because they POST. |
| Focus | 2px solid accent outline (rgb 191,69,32) on every tabbed control (shell, chips, toggle, links, buttons). The search INPUT has no outline: a shell element, not this page. |
| Contrast | Kind pill 5.90 (doc). Detail text on paper 6.11. Both pass 4.5. |
| No JS | Page is complete. 1 h1, 39 rows open, Confirm and Dismiss are real forms at 44 px, no overflow at 390 (scrollWidth 390). Page height 12,286 px at 1440 and 20,951 px at 390. |
| Reduced motion | The caret transition is disabled under `prefers-reduced-motion`. |
| Detector | Same 4 items as Phase 1: overused-font (Geist, mandated), single-font (false positive), em-dash-overuse (141, the notes block and shell titles, outside B1 scope), numbered-section-markers (false positive). Nothing new. No side-stripe, gradient text or glass. |
| Tests | `pytest -q tests -k "180 or 181 or 134 or 207..212 or site_crawl or render_site or findings"`: 66 passed, 2 skipped. |
| pr.md claims | Page heights 5,417 and 11,682 are correct. "Kind badge Geist 13/500": FALSE (D2). Other claims check out. |

## Minor notes (not blocking)
- The detail lines still print ISO dates ("Last edited 2026-08-05"). The Since column is short. This is generator copy and test_180 pins it.
- Page is still 5,417 px tall and the 83 KB notes block is still there (recorded as not fixed; out of scope).
- The footer placeholder dash and the 44 px page title are shared-shell issues, recorded as not fixed.

## Scores (re-scored)
- Critique: 27/40 (visibility 3, match 3, control 2, consistency 3, error prevention 3, recognition 3, flexibility 2, minimalism 3, recovery 3, help 2). Loses points for D1 and for the missing undo.
- Audit: 15/20 (a11y 4, perf 2, responsive 4, theming 4, anti-patterns 1). Anti-patterns is low only because of the notes block (141 em dashes).
