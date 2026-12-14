# B9 Resync page: fixes

Not committed. Commands: clarify, harden, adapt, distill. Page CSS is between the `/* ux:resync */` markers in `site/assets/lookout.css`; JS is in the resync block of `site/assets/lookout.js`. No change to `render_site.py`, `serve_site.py`, `trace_view.py` or any API.

## Before / after

| State | Before | After |
|---|---|---|
| Panel open, 1440 | ![](before/a1-open-1440.png) | ![](after/a1-open-1440.png) |
| Panel open, 390 | ![](before/a1-open-390.png) | ![](after/a1-open-390.png) |
| Mid-run (simulated), 390 | ![](before/a1-open-sim-390.png) | ![](after/a1-open-sim-390.png) |
| Mid-run (simulated), 1440 | ![](before/a1-open-sim-1440.png) | ![](after/a1-open-sim-1440.png) |
| Closed, 1440 | ![](before/a1-closed-1440.png) | ![](after/a1-closed-1440.png) |
| Closed, 390 | ![](before/a1-closed-390.png) | ![](after/a1-closed-390.png) |
| No JS /resync.html, 1440 | ![](before/a1-nojs-page-1440.png) | ![](after/a1-nojs-page-1440.png) |
| No JS /resync.html, 390 | ![](before/a1-nojs-page-390.png) | ![](after/a1-nojs-page-390.png) |

## Issue by issue

- **Sign-in state honesty (4): partly fixed.** The idle label stays the honest "Sign-in is checked when a run starts". The dot is now a hollow ring while the state is unknown, and turns green or accent only once a real state arrives (a solid grey dot read as a state). Showing the real state on open needs `/resync/status` to return it when idle. That is a serve_site change, so not done.
- **Progress list on phone (8): partly fixed.** Tighter gaps, the sign-in box is no longer indented (wider text, fewer wrapped lines), step rows are 36 px. The step list starts about 55 px higher. On Start the status line scrolls into view, and on failure the first failed step does (instant under reduced motion). Steps 5-7 still need a scroll on an 844 px phone.
- **Spacing and alignment (9): fixed.** Sub-copy has one line height and sits flush under its label. Pending marks are outlined with a muted label, so done, running and failed stand out. Failed labels are bold as well as accent coloured with a `!` glyph.
- **Copy (10): kept.** "Log in" is used consistently. "Mac" is kept (the mock's "Mac mini" is not verified). The "10 min" estimate is the app value, not the mock placeholder.
- **Post-run state (12): fixed in code, not run live.** Success used to reload the page with no trace. Now a `sessionStorage` flag is set before the reload, and afterwards the panel opens with "Resync finished. These pages show the new data." and the steps painted from the last run. A failure keeps the panel open with the summary in the accent colour.
- **Not done:** no-JS `/resync.html` defaults to the first target (a static page cannot know the referrer). The Trace result-injection glue fix is not approved, only recorded.

## Score estimate
Critique 23 -> about 30/40. Audit 13 -> about 16/20. Most of the gain came from A1; this package adds status honesty, reduced-motion-safe scrolling and post-run feedback.

## Tests
`pytest tests/test_106, 108, 187, 189, 215`: 52 passed. Visual checks at 1440 and 390 with JS, and `--nojs` at both widths. Start resync was not clicked; the mid-run shots set step classes by hand, so the post-run message and scroll-into-view are not exercised against a real run.

## Remaining items
- Real sign-in state on open (serve_site).
- Steps 5-7 below the fold on a short phone mid-run.
- Post-run auto-open untested against a live run.

## Needs a decision
1. Let `/resync/status` (or a new read) return the sign-in state when idle, so the panel can show "Signed in" on open?
2. Keep the panel auto-opening after a successful run (implemented, easy to remove), or leave the page plain after the reload?
3. Static `/resync.html`: keep the first target as scope, or generate per-project pages?
