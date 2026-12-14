VERDICT: PASS

# B8 Diagram index: review, round 1

Page `/perf-coach/diagrams/index.html` at 1440 and 390, JS on and off, against `Diagrams.dc.html`. I rebuilt the site and measured with Playwright on http://127.0.0.1:9167. Code was not edited.

## Phase 1 P0/P1 status

| Issue | Result | Evidence |
|---|---|---|
| P1-1 phone content below fold | Fixed (A3) | At 390, h1 y=177 (was 634) and first card y=485 (was 902). The sidebar is now below the content. |
| P1-2 card surface | Fixed | `.dx-card` bg rgb(255,255,255) on a rgb(245,245,245) page. |
| P1-3 title | Fixed | h1 is Instrument Serif 44 px at 1440 and 36 px at 390. The lead has the mock sentence. |
| P1-4 reason copy | Fixed | "training-log.js, training.js make ..." agrees in number. Each reason starts "Not built yet:". |
| P1-5 missing band | Fixed | Four `.dx-band` elements, bg rgb(253,246,243), 150 px, with reason and button inside. |

All five are fixed. No P0 or P1 remains.

## Measurements

- **Overflow:** scrollWidth is 1440 at 1440 and 390 at 390. There is no horizontal overflow.
- **Columns at 1440:** screen grid is 3 x 352 px, system and feature grid is 4 x 260 px. The mock has 3 and 4+.
- **Chips:** 40 px high at 1440 and 44 px at 390. They carry `aria-pressed`, and a click flips it (`true,false,false,false` becomes `false,false,true,false`). Filtering hides a whole section (the "Training Log" section hides when System is chosen).
- **Build button:** 130 x 40 at 1440, 44 high at 390. Accent text rgb(191,69,32) on white is about 5.2:1. The disabled state, opacity .6, applies only when the page is not served by `serve_site`. It has a `title` that says why.
- **Other text contrast:** muted rgb(79,93,117) on white is about 6.5:1. Ink on `--accent-tint-2` is above 11:1. No text is under 11 px in the cards.
- **Focus:** Tab order is shell, then chips, then cards. Every stop shows a 2 px solid accent ring. The search input shows a 3 px ink outline from the shell, which is acceptable.
- **No JS:** all 9 cards are visible, the content is complete, and there is no overflow at either width. The chips show their labels but do nothing, which was the same before the change. The Build button is disabled.
- **Detector:** 3 hits, all the same false positives as phase 1 (Geist is the mock font, "single font" and the "numbered markers" advisory). Nothing new.
- **Prohibited patterns:** no gradient text, no glass, no side-stripe borders. Borders are full dashed or solid rings. No em dashes in the copy. The page has no animation, so reduced motion is not a concern.

## pr.md claims

I checked each claim against the page and they are accurate. These are the chip counts "All · 5 of 9, System · 0 of 1, Screens · 0 of 3, Features · 5", the 40 px chips, the 3-column and 4-column grids, the hidden kind label on screen cards, and the 1.5 px ink border on system cards. The system card is missing here, so it shows a dashed accent border instead.

## Tests

The 5 related test files give 26 passed. A wider `-k` run over `tests` fails at collection on 10 unrelated files (pre-existing, as pr.md says). Those errors are not caused by this change.

## Defects (all P2 or lower, none block)

1. **P2: `.dx-reason` text for missing cards.** It says "Check the run log, then build it." but the page has no run-log link. The text points at something the user cannot reach from here. pr.md records the missing link and no route exists. Consider dropping the sentence or naming the file.
2. **P3: reason wording is inconsistent.** Screen cards say "Not built yet: ...". The system card (`[data-kind=system]`) says "The code index has no screens, routes or tables to draw yet." with no prefix.
3. **P3: chips are inert without JS.** `button.filter-chip` with `data-dx-filter` does nothing without JS and is not hidden. This is unchanged from before.
4. **P3: the filter has no announcement.** One `aria-live` region exists on the page, but it is not this filter. pr.md already notes that no result count is announced.
5. **P3: the screen section is titled "Training Log" instead of the mock's "Training screen".** The footer shows no sha (`develop · 2026-08-19`). Both are recorded in pr.md as needing a decision or as a data gap.

No regressions found: the shell, sidebar and footer are unchanged, and the phone layout improved.

## Scores

### Critique: 29 / 40

| Heuristic | Score |
|---|---|
| Visibility of system status | 3 |
| Match system / real world | 3 |
| User control and freedom | 3 |
| Consistency and standards | 3 |
| Error prevention | 3 |
| Recognition over recall | 3 |
| Flexibility and efficiency | 2 |
| Aesthetic and minimalist | 4 |
| Error recovery | 3 |
| Help and documentation | 2 |
| **Total** | **29** |

This is slightly below pr.md's estimate of 31, because the "run the log" advice has no destination and the mock's explainer panel is absent.

### Audit: 18 / 20

| Dimension | Score |
|---|---|
| Accessibility | 3 |
| Performance | 4 |
| Responsive | 4 |
| Theming | 4 |
| Anti-patterns | 3 |
| **Total** | **18** |

Accessibility loses a point for the missing filter announcement. Anti-patterns loses a point because the four dashed boxes still look alike.
