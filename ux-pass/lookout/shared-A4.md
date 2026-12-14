# A4 shared diagram sizing (S13)

## Changed
Only `site/assets/lookout.css`, new block `/* ux:a4 */` before the `ux:diagrams` marker. No Python edited.
- `.trace-diagram, .mp-diagram`: `overflow-x: auto`, thin scrollbar, `overscroll-behavior-x: contain`.
- `.trace-diagram`: card surface (`--paper-2`, `--rule-solid` border, 12px radius, padding), so it reads as the scroll container.
- `.trace-diagram::before, .mp-diagram::before`: sticky text cue "Scroll sideways to see the whole diagram" (12px), shown at max-width 720px only.
- At max-width 720px, `.trace-diagram svg` gets a min-width by natural viewBox width: 1200px default, 790px (7xx), 1760px (17xx), 2660px (26xx), 3000px (29xx), 3100px (3xxx). Node text renders at about 1x (11 to 12px) and link targets are full node size.
- `:focus-visible` outline for the containers.

## Verified
- Trace race-finish-estimate and week-board at 390, Trace at 1440 (diagram unchanged, fills the card), Map race-finish-estimate at 390 and 1440, Trace at 390 with no JS. Screenshots: `ux-pass/lookout/a4-*.png`.
- Trace at 390: the diagram scrolls inside its card at about 1x and the cue is visible. Side panel and text list still render without JS.
- Tests: test_131, test_133, test_173, test_134 pass (37). Other collection errors are the missing `dotenv` module in this venv, not related to this change.

## Remains
- Map: `.mp-diagram` already scrolled; it gets the cue only. Its canvas is fixed-pixel (750px wide), so text is already 13px. The stacked bands are B6.
- Diagrams index: I did not change thumbnails (`.dx-thumb svg`, height 90px, `aria-hidden`, text stripped). They are decorative and the whole card is a link, so no sizing change was needed. `.dx-*` card surface and targets belong to B8. I did not screenshot the index at 390 or 1440 after the edit.
- Wide Trace diagrams (2600px and more) need a lot of sideways scrolling. The fix is the B2 side panel and selected-node cue, plus the text list.
- Trace result-injection glue fix: not approved, only recorded.
- The cue is hidden above 720px, so a diagram wider than the viewport at 1440 shows no cue. Only the 1156px and smaller diagrams fit; the 1752px and wider ones scroll silently on desktop.
