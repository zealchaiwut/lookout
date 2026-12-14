# Shared package A2: tokens and base styles

## What changed
- `site/assets/lookout.css`
  - New tokens `--ink-2` (= `--muted`, so the `var(--ink-2, ...)` rules in `project_home.py` now resolve) and `--rule-ctl` (control borders, about 3.5:1 light; `--rule` left alone for decorative dividers).
  - `.chip, .filter-chip` is one component (cursor, `--rule-ctl` border); the later `.chip {min-height:28px}` is removed. `.filter-chip[aria-pressed=true]` and `.chip.on` share the active style.
  - `.btn` 40px desktop, 44px at max-width 720px (also chips). `.btn-secondary` and the findings select use `--rule-ctl`.
  - Surfaces: `.mp-diagram`, `.mp-box`, `.mp-selected`, `.mp-also`, `.tp`, `.mp-filter`, `.shell-search` now `--paper-2`; `.mp-band` is `--paper` (band tone); `.mp-table` uses `--kind-doc-bg`. Fixed `.tp dt` (undefined `--text-muted`) and `.tp-kicker` (`--mono`).
  - Base: `font-family: inherit` for select, button, input and textarea. One accent `:focus-visible` ring for a, button, summary, input, select, textarea, .chip, .filter-chip, .btn and [tabindex]. Bare inputs inside bordered wrappers (shell search, trace field, map filter) ring the wrapper via `:focus-within`. `outline:none` is removed from the shell search, trace and map filter inputs.
  - Link colour: `.content a` (excluding btn, chips, cards, map and diagram tiles) uses `--link` (#2e5aa8 light, #8fb0e0 dark). Global `a` stays accent for the shell and sidebar.
  - Phone (max-width 720px): inline links in `.content` p, li, dd and td, plus the finding, panel and map link rows, get a 44px hit area through padding with matching negative margin.
- `render_site.py`: fonts URL now Geist 400, 500, 600, 700 (`display=swap` was already there); shell search border, surface and `outline:none` removed.
- Chip semantics: `aria-pressed` added in `features_page.py`, `diagrams_index.py`, `screens_page.py` and `findings.py`, and kept in sync in `lookout.js` (features, diagrams, screens, findings filters). Map `.mp-switch` already had it.
- Conflicting local chip rules removed: `features_page.py` `.chip`, `diagrams_index.py` `button.chip` (and `.dx-card` background to `--paper-2`). `wiki_page.py` inline evidence chips scoped to `.chip[class*="chip-"]` so they stay small, and `.wiki-chips .chip` uses `--paper-2`. Screens `.sc-chip` is untouched.

## Verified
- Re-measured first: Resync backdrop and focus trap (sprint 35) untouched. The rest of A2 was still open on this code.
- Diagrams (1440, JS on): chips now 40px pill and active state correct, cards white. Map (1440): white boxes and cards, tinted bands and tables, blue links. Findings (390, no JS): page renders; I only looked at the overall shape because the screenshot was too tall to read.
- Tests: `-k "wiki or 162 or 173 or 181 or 187 or 207..212 or 179 or features or findings or screens or trace or map or diagram or site_crawl"` gave 369 passed. The 2 failures (`test_126 tunable_values`, `test_static_site__88 ac10`) are on the known-failing list.

## Remains
- Not checked at 390 px with JS on, or in dark mode.
- The footer stamp (S10) and `code` px sizes (S11) are out of A2 scope.
- Hard-coded `var(--bg)` card backgrounds on screens (`.sc-chip`, `.sc-frame`, `.sc-box`) and on project_home are left for pages B4 and B7.
- The 44px inline-link padding on phone is untested against dense lists and may need a per-page tweak.
- Trace result-injection glue bug: recorded only, not touched.
