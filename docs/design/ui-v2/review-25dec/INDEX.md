# Lookout review, 25 Dec: design index

Canvas: https://claude.ai/artifact/RRVtVJGVT2qHuHtnC47WF3#page-r25dec

Each board has two copies, as HTML and PNG:
- `<board>` is the clean one. **Build from this.**
- `<board>-changes` has the orange numbers and the legend. Reviewers use it. Never build the orange parts.

## Decisions (Zeal, 26 Dec)

1. Features opens on what the app does. Sorting names is its own page.
2. Trace follows one action at a time, instead of showing the full call tree.
3. Training Load is a feature of its own (confirmed).
4. The option 6 graph look stays. These changes are about fit and content.

## Boards

| Board | Size | Page | data-ref names |
|---|---|---|---|
| M1-map-wide | 1886 x 1116 | Map, wide window | page.full-width, feature.views, map.viewer |
| M2-map-laptop | 1406 x 960 | Map, laptop | feature.views, map.hint |
| M3-map-phone | 388 x 1032 | Map, phone | map.phone-switch, map.outline |
| T1-trace-wide | 1886 x 1112 | Trace, wide window | feature.views, trace.steps, trace.viewer |
| O1-overview | 1406 x 1002 | Overview | ov.description, ov.questions, ov.runs |
| F1-features | 1406 x 812 | Features | ft.title, ft.sort-banner |
| F2-sort-question | 1406 x 904 | Sort names, one question | sort.piles, sort.question, sort.rename, sort.evidence |
| F3-sort-change-name | 1406 x 950 | Sort names, change name and undo | sort.rename, sort.undo |
| F4-sort-pile | 1406 x 850 | Sort names, a whole pile | sort.pile |

## What the numbers mean

| Mark | Change | Boards |
|---|---|---|
| 1 | Pages use the whole window | M1, M2, M3, T1, O1 |
| 2 | The map fills its panel and opens fitted | M1, M2 |
| 3 | The trace fills its panel, details beside it | T1 |
| 4 | Confirm, Merge into, Dismiss and Rename became one question | F1, F2, F3, F4 |
| 5 | Made for someone learning the project | M1, T1, O1, F1 |
| A | Files missing from the map are back | M1 |
| B | "What starts it": API routes and jobs, with lines | M1 |
| C | Selected panel beside the map, plain words first | M1 |
| D | Trace labels corrected | T1 |
| E | Overview uses the PRODUCT.md description | O1 |
| F | Nothing shown twice on Overview | O1 |
| G | Features and Map agree on the count | F1 |
| H | Evidence points at real code, not migrations | F2 |

## Sample data, not targets

- The pile sizes (11, 6, 12, 121) were sorted by hand for the mock.
- "6 features, 150 left" assumes Training Load is confirmed and nothing else changed.
- Line numbers, dates and the build stamp come from the 23 Dec build.
