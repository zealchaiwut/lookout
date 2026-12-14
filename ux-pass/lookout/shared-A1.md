# Shared A1: Resync panel (S7)

Not committed. Commands applied: harden, normalize, clarify, adapt, colorize.

## What changed

### `render_site.py`
- `_resync_forms`: scope rows are `label.rs-opt.rs-card` (bordered cards); step marks carry `data-n`; sign-in block has `.rs-signin-head` with a `.rs-dot` status dot; new `p.rs-summary[role=status][aria-live=polite][data-summary]` above the step list; new `p.rs-explain` (the failure explainer from the mock, using the existing LOGIN_FIX wording).
- `render_shell_header`: panel is now `#resync-panel[role=dialog][aria-modal=true][aria-labelledby=resync-title]` with `.rs-head` (`h2.rs-title` "Resync", `button.rs-close[data-resync-close][aria-label="Close resync panel"]`) and `p.rs-intro` (the old hint, moved to the top). A `div.resync-scrim[data-resync-scrim]` is added. The toggle gets `aria-controls="resync-panel"` (JS adds `aria-expanded`).
- The inline panel CSS (`.resync-panel`, `.rs-*`, `.resync-hint`, `.resync-page`) is removed from the shell CSS. `.shell-resync` stays inline (it is the A2/A3 shell area).

### `site/assets/lookout.css` (new "Resync panel" block at the end)
- `.resync-panel` is 420px wide, sits below the top bar (`--rs-top`, set by JS) on wide screens, and is full screen on phone. `.resync-scrim` is ink at 28% (desktop only).
- `.rs-card` has a 1px `--rule-solid` border, and 1.5px `--ink` when checked (`:has(input:checked)`).
- `accent-color: var(--ink)` on the panel and form. Focus rings use `--accent`. `.rs-close` is 44x44. Start is 16px/600.
- Title uses `--font-title` at 36px (30px on phone). Sign-in dot colours are `[data-state=ok]` (`--ok`) and `[data-state=needs_login]` (`--accent`).
- The slide-in animation runs only under `prefers-reduced-motion: no-preference`.

### `site/assets/lookout.js`
- Toggle logic is rewritten. It handles open and close, `aria-expanded` on every toggle, and focus moving to the close button on open. Esc, the × button and a scrim click all close it and return focus to the trigger. Tab is trapped inside the panel while it is open.
- The scrim has no `hidden` attribute because test_108 forbids it in the markup. Visibility is the `.open` class.
- `paint()` now sets step glyphs (✓ done, • running, ! failed or needs login, the number when pending) and a status line "Step N of M running" / "N of M steps need attention" / "All M steps finished". It sets `data-state` on the sign-in block.
- The old `[data-capture]` handler (ticks the checkbox) is kept. "Capture now" links also carry `data-resync-toggle` (test_187), so the shared toggle opens the panel for them.

## Verified
- Page `/perf-coach/index.html` at 1440 and 390, panel closed and open. Screenshots are in `ux-pass/lookout/resync/shots/a1-{closed,open,open-sim}-{1440,390}.png`. The sim shot sets step states by hand because I did not click Start.
- With Playwright at both widths: `aria-expanded` goes false to true, focus lands on the close button, Esc closes and focus returns to the toggle, the × button closes, a scrim click closes (1440), no page errors, no horizontal overflow (scrollWidth equals the viewport width).
- JS off, `/perf-coach/index.html`: the panel and scrim are not shown, and the toggle is a plain link to `/resync.html`. JS off, `/resync.html` at 1440 and 390: the full form renders (`a1-nojs-page-{1440,390}.png`).
- Tests: `tests/test_106, 108, 187, 189, 215` give 52 passed. I installed pytest, requests and pyyaml into the worktree `.venv`; that is an environment change, not a repo change.

## Remains
- The sign-in label is static on an idle panel ("Sign-in is checked when a run starts"). `/resync/status` returns `signin` only for an active or recent run, so showing real state on open would need a serve_site change, which is out of scope.
- The no-JS `/resync.html` still defaults to the first target (`render_site.py` `render_resync_page_body(targets[0])`); the page is a static one, so it cannot know the referring project.
- On phone the step list still sits below the fold after Start (a one-line status above it helps, but there is no auto-scroll).
- `.shell-resync` and the top-bar focus ring belong to A2/A3. The panel title uses `h2` with `border: 0`, so the global `h2` rule does not apply; A3 should keep that in mind if it changes `h2`.
- Post-run success still reloads the page (`location.assign`), so "All steps finished" is never seen on success. Left as is (behaviour).
- Copy "Mac" vs the mock's "Mac mini", and "Log in" vs "Sign in": kept the real wording, which uses "Log in" consistently.
