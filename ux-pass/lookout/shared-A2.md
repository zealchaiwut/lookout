# Shared package A2: tokens and base styles

## What changed
`site/assets/lookout.css`
- Tokens: `--ink-2: var(--muted)` (fixes the undefined token used in `project_home.py`); `--rule-solid` darkened (#c9cdd6 to #aab0bd, dark #44444e to #5a5a66) so chip, card and panel borders carry meaning. `--rule` (hairline dividers) is unchanged.
- Surfaces: `.card`, `.panel` borders use `--rule-solid`. Map tokens un-inverted: `.mp-diagram`, `.mp-box`, `.mp-selected`, `.mp-also`, `.tp`, `.mp-chip` are `--paper-2`; `.mp-band`, `.mp-table` are `--paper`; `.mp-switch` track is `--rule-soft` with a `--paper-2` pressed state. Fixed `.tp` using undefined `--mono`/`--text-muted`, and `.mp-switch button` `font: 500 14px inherit` (invalid shorthand).
- Chip: `.filter-chip` is the chip. Removed the later `.chip { min-height: 28px }`. `a.chip`, `button.chip`, `.filter-chip` are 40px (44px at 720px and below). Static `span.chip` (wiki evidence tags) stays small. `.chip.on` and `.filter-chip[aria-pressed="true"]` share the active style.
- Buttons: `.btn`, `.btn-secondary` 40px desktop, 44px at 720px and below.
- Base: `select, button, input, textarea { font-family: inherit }`. One accent `:focus-visible` ring for `a, button, summary, input, select, .chip, .filter-chip, .btn`. The shell search now shows the ring through `.shell-search:focus-within`, so there is no bare outline removal.
- Link colour: `.content a` (excluding `.btn`, `.card`, `.chip`, `.filter-chip`, `.mp-box`) uses `--link` (#2e5aa8, lighter in dark mode). Card h3 and the map picker go back to ink, so accent stays for the focal element and a few markers.
- Phone: inline links in `p`, `li`, `td` and `.mp-links`, `.wiki-links`, `.tp-links` get a 44px hit area through padding and negative margin.

`site/assets/lookout.js`: new block that sets `aria-pressed` on filter chips and view switches (`[data-dx-filter]`, `[data-filter-status]`, `[data-filter-kind]`, `a.chip[data-filter]`, `[data-sc-filter]`, `[data-sc-vp]`) and keeps it in sync with the class through a MutationObserver. No generator markup changed.

`render_site.py`: `FONTS_URL` now requests Geist 400, 500, 600, 700 with `display=swap`.

## Verified
- Pages: Overview and Map at 1440 and 390 with JS on, Findings at 390 with JS on and at 1440 with JS off (screenshots in /tmp/a2). The first Map screenshot showed the selected picker item in blue on a dark fill. I fixed that by using `:where()` for the link exclusions. The Map 390 screenshot after the fix is clean.
- Overview: links are blue, the one accent element is the "Review" row, card surfaces are white, and the shell search shows no focus outline removal.
- Tests: `test_162`, `test_readability_fixes__92`, `test_106`, `test_108`, `test_173`, `test_181`, `test_170`, `test_195` pass (77 tests). The full suite cannot run here because `dotenv` is missing in the venv. That is unrelated to this change.

## Remains
- `.chip` is still defined separately in `features_page.py:468` (inline `.chip` with `--text`/`--bg`), `wiki_page.py:523`, and `diagrams_index.py:22`. These cascade after `lookout.css`, so page packages B3, B5 and B8 should delete them and move to `.filter-chip`.
- `aria-pressed` is added by JS. Without JS the chips are inert anyway (findings, diagrams), and the static markup has no state. B1, B3 and B8 should emit it server-side.
- `site/style.css` is generated from `render_site.py` CSS. I did not change global `a { color: var(--accent) }` there, only overrode it in `.content`. Sidebar and shell links keep their own colours. I did not check focus ring appearance against the orange `.shell-projects summary` border.
- Not measured numerically (focus ring, 44px link hit areas on phone): checked by screenshot and CSS only. Nothing was committed.
