# A1: Resync panel as a shared component

## Already fixed by sprint 35 (re-measured, left alone)
Close button (`.resync-close`, aria-label "Close Resync panel"), Esc, scrim click (`.resync-backdrop[data-resync-close]`), focus into the panel on open and back to the trigger on close, Tab trap, `role=dialog` + `aria-modal` + `aria-labelledby`, 28 px "Resync" title, phone icon-only toggle. Verified live: all four dismiss paths work and focus returns to `.shell-resync`.

## Changed
- `site/assets/lookout.css`: all panel CSS moved here from `SHELL_CSS` in `render_site.py` (`.resync-panel`, `.resync-backdrop`, `.resync-head/-title/-close/-hint/-page`, `.rs-*`). Additions:
  - `.rs-scope` bordered scope rows (1 px `--rule-solid`, 1.5 px `--ink` on `:has(input:checked)`), centred.
  - `accent-color: var(--ink)` on the radios and checkboxes.
  - `.rs-status` live-status line; `.rs-note` right-aligned and wrapping.
  - Panel border uses `--rule-solid`; the sign-in box matches.
  - Phone (max 720 px): the panel is `calc(100% - 32px)` wide, so a 32 px strip of dimmed page always stays visible to tap (no trap). On desktop it is `min(520px, 100% - 40px)`.
  - Close button gets `font: inherit`.
- `render_site.py`: removed the moved CSS; `rs-scope` class on the two scope labels; `aria-controls="resync-panel"` and `aria-expanded="false"` on the toggle (JS already updates it); `<p class="rs-status" role="status" aria-live="polite" data-rs-status>` before the step list; `data-n` (step number) on each `.rs-step`.
- `site/assets/lookout.js` (resync `paint`): step mark glyphs (✓ done, • running, ! failed or needs login, number otherwise); writes the status line ("Running: 2 of 7 steps done.", "Finished with 1 step needing attention.").

## Verified
- Playwright on `/perf-coach/index.html`, 1440 and 390, panel closed and open, plus simulated step states (shots in `/tmp/a1/`): `aria-expanded` true then false, focus lands on the close button then returns to the trigger, Esc, scrim click and × all close, no horizontal overflow (scrollWidth equals viewport).
- JS off: `/resync.html` at 390 shows the full form and the step list with numbers, no panel or backdrop.
- Tests: `pytest -k "211 or 207 or 208 or 209 or 210 or 212 or site_crawl or resync or render_site"`: 61 passed, 2 skipped. (The existing 211 test still sees the phone `.shell-resync-label` rule in `style.css`.)

## Remains (not in A1 scope or needs data)
- The mock's intro paragraph is still the small hint below the form; the failure-explainer note is absent (copy, belongs to the Resync page package).
- Sign-in block still shows the generic "Sign-in state" label until a run is polled, and no status dot; needs the `/resync/status` `signin` field on open (JS fetch only runs the paint when `st.running`).
- Mock panel is 420 px with the top bar kept visible above the scrim; here it stays full height at 520 px over the bar on desktop (the toggle is under the scrim, but the close button, Esc and scrim click cover it).
- Copy nits: lowercase project slug in "perf-coach only", "Sign in" vs "Log in" wording.
- On phone the step list is still below the fold during a run (the panel does not scroll to it).
- Real run states (failed, needs login) were checked by setting classes, not by clicking Start resync.
