# Screens (B4): phase 2 fix

Files: `screens_page.py`, `site/assets/lookout.css` (between `/* ux:screens */`), `site/assets/lookout.js` (Screens block only). Fixture (synthetic capture, built with the real `screens_page.build()`) lives in /tmp, not in the repo. The served vault has no capture, so `screens-*` shots show the empty state and `populated-*` shots show the fixture. The fixture adds a changed route `/settings` with no previous image, to exercise the Before/after target fix.

## Before / after

| View | Before | After |
|---|---|---|
| Empty, 1440 | ![](before/screens-1440.png) | ![](after/screens-1440.png) |
| Empty, 390 | ![](before/screens-390.png) | ![](after/screens-390.png) |
| Empty, 1440 no JS | ![](before/screens-1440-nojs.png) | ![](after/screens-1440-nojs.png) |
| Populated, 1440 | ![](before/populated-1440.png) | ![](after/populated-1440.png) |
| Populated, 390 | ![](before/populated-390.png) | ![](after/populated-390.png) |
| Populated, 1440 no JS | ![](before/populated-1440-nojs.png) | ![](after/populated-1440-nojs.png) |

## Fixed

- **P1-1 No-JS dead controls.** Viewport switch and filters carry `data-sc-js hidden` and lookout.js reveals them, so without JS they do not render. Without JS each grid gets a "Desktop" / "Phone" heading (hidden when JS runs), so the stacked grids are labelled.
- **P1-2 Before/after link target.** The link is only emitted on the Desktop grid and only when the previous image exists (same check as the compare section). Verified with the `/settings` fixture route: no dangling link.
- **P1-3 Dark mode.** All hard-coded hex values in the page CSS replaced with tokens (`--rule-soft`, `--paper-2`, `--ink`, `--ok`/`--ok-bg`, `--accent-tint`, `--kind-bug`, `--accent-tint-2`, `--rule`, `--rule-ctl`, `--paper`). Not rendered in dark; contrast follows from the token pairs.
- **P1-4 Phone controls.** Review round 1 D1 fixed: the 44px switch rule now uses `.sc-bar .sc-seg button` so it beats the inline 38px rule (measured 44px at 390). The "How capture works" link (`.sc-missing a`) is now 32px on desktop and 44px on phone (was 21px). The active switch button has a 1px `--rule-ctl` ring so it reads in dark mode. At 720px and below the viewport switch is full width, card links 44px high, the grid is one column. Desktop link rows are 32px high.
- **P2-2 Grid width.** Grid and boxes capped at 1360px instead of 72ch. This is a page-scoped override of the shared rule; at 1440 the sidebar still limits the column to about 3 cards, which matches the sidebar layout from sprint 35.
- **P2-3 Empty state.** Steps list is left aligned inside the dashed card.
- **P2-5 Placeholder copy.** "Source · UAT" chip only shows with a real `base_url`; `{plan_id}` titles read "Plans › Detail"; the config sample is labelled as an example when no UAT block exists.
- **P2-6 State and zero results.** Viewport buttons have `aria-pressed`; a filter with count 0 is disabled; if a filter still leaves nothing, a message ("No screens match this filter. Choose All to see every screen.") shows.
- **P2-7 Images.** All images (cards, before, after) are lazy with `decoding="async"` and real `width`/`height`; CSS keeps `height:auto`.
- Chips use the shared token borders/fills (chip border `--rule-ctl`).

## Already fixed by sprint 35 (re-measured)

- Page title is now the 40px Instrument Serif title (P2-1).
- Filter chips are the shared `.chip` with `aria-pressed` and the 44px phone rule from the shared pack; phone shell and sidebar no longer push the title 650px down (P3-3).
- `.sc-grid` is excluded from the 72ch cap in the shared rule (part of P2-2).

## Not fixed

- P2-4 (collapse config box into the empty state): needs a content decision, see below.
- P3-1 card badge position, P3-2 swapping `.sc-*` for shared classes: low value, risk of regressions on the board; left.
- Mock differences 4, 8, 10, 11 (header layout, caption inside frame, mono figure labels and linked hashes, two column "How capture works"): layout rework, not in this package. Commit hashes are not links because no commit URL data exists on the page.
- Chip rows still 28-35px on desktop; dark mode was not screenshotted.

## Score estimate

Critique about 28/40 (was 24). Audit about 15/20 (was 11): theming 1 to 3, accessibility 2 to 3, performance 3 to 4, responsive 2 to 3 (not all shell targets are under this page's control).

## Tests

`pytest -q tests -x -k "screens or 207 or 208 or 209 or 210 or 211 or 212 or site_crawl"`: 63 passed, 2 skipped. Site rebuilt with `render_site.py` (277 pages).

## Needs a decision

1. Should the empty state absorb the "How capture works" box (P2-4), or keep both?
2. Should Screens keep the sidebar (the mock board has none)? It limits the grid to 3 columns at 1440.
3. Sign-in chip and Source URL chip could not be checked with real data (no `uat` config in the vault).
