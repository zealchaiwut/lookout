# S3 Feature review

- Date: 2026-12-07
- Sprint label: sprint-28
- Default labels: lookout, ui-v2, features (plus `backlog`; the `uat` tag is omitted because it collides with the `UAT` state label)
- Sprint goal: Reviewing the 151 suggested features is fast: one at a time, with evidence, hints and keyboard shortcuts.
- Depends on: S1.
- Status: queued (created; dispatch after dependencies merge)

## Context

features_page.py renders the catalog and catalog_review.py applies confirm, merge, rename and dismiss through the serve_site POST /features endpoints. The layout makes 151 suggestions slow to review. Board: Features.dc.html. Keep catalog_review.py as the only writer of features.yaml.

Design source: docs/design/ui-v2/ (SPEC.md plus one .dc.html mockup per page, exported from the Lookout UI review v2 canvas). Read SPEC.md and the boards named in each ticket before coding; match layout, copy, tokens and behaviour. The boards are mockups, not code to ship: rebuild each page in the site generator (render_site.py and the page modules) and assets/lookout.css and assets/lookout.js.

Invariants: one script (assets/lookout.js, defer); JavaScript may drive interaction but every page shows its content with JavaScript off; POST endpoints stay localhost only with the origin check from #150; human-owned files (features.yaml, decisions.md, the findings review file) change only through explicit user actions; standard library only, except the optional capture extra introduced in S7; placeholders in the boards ([N], [value], [UAT url]) are never shipped as copy.

## Prompts

```
Rebuild the Features page to Features.dc.html. Header with title, one-line explanation and a progress bar (reviewed of total, confirmed count). Filter chips: To review, Confirmed, Dismissed with counts, Has a screen, Likely duplicates. Left: suggestions for one area at a time (area name, count, Next area link), each row with label, mono entry point and status badge, selected row highlighted. Right: detail panel with kind label, title, summary, action row (Confirm primary, Merge into with a select of confirmed features, Rename, Dismiss), and an evidence column: entry point, files, found by, linked to code. Without JavaScript every row is a link to a detail anchor and actions are the existing forms. AC: perf-coach shows Racing (or the first area with pending items) with its suggestions; filters and counts match features.yaml; the page works with JavaScript off.
---
In lookout.js, submit review actions with fetch to the existing POST /features endpoints, update the row badge and counts in place, and move the selection to the next pending suggestion. Rename edits the label inline (Enter saves, Escape cancels). Merge into uses the select. Keys: C confirm, M focus merge select, R rename, D dismiss, J and K next and previous, ignored while typing in a field. Show a small undo toast for 8 seconds that reverts the last action through the same endpoint. AC: confirming ten suggestions with C needs no page reload and leaves features.yaml with exactly those ten changed lines plus dates; undo restores the previous line byte for byte; shortcuts never fire inside inputs; feature_catalog.py lint passes after a review session.
---
For each suggestion compute hints from the code index and feature graphs: shares N files with a confirmed feature, is called by its entry point, or has a near-duplicate label; show the strongest as the hint box (Looks like part of X, with the reason) and pre-select X in Merge into. Likely duplicates filter shows suggestions with a hint. Add the Where you see it slot: the screen this suggestion appears on from the screens map, rendered as a screenshot when S7 captures exist and as a screen name card until then. AC: race calibration on perf-coach hints Race finish estimate with the shared-files reason; the Likely duplicates count matches the hints; suggestions with no screen hide the slot.
```

## Posted issues

| # | Title | Issue |
|---|---|---|
| 1 | Feature review page: queue and detail | #170 |
| 2 | Review actions without reload and keyboard shortcuts | #171 |
| 3 | Merge hints and screen evidence | #172 |
