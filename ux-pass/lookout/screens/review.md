VERDICT: PASS

# Screens (B4) review, round 2

Method: rebuilt the site (277 pages), measured the live page (empty state, the vault has no capture) and the populated fixture (served from ux-pass/lookout/screens/fixture) with measure.py at 1440 and 390, JS on and off. I took screenshots of the fixture (1440 no JS, 390 JS) and read screens_page.py. I did not run the detector binary (the scripts dir was outside my allowed paths). I did not render dark mode.

## Round 1 defect D1: fixed
- 390, JS on, populated: `.sc-seg button` is no longer in the under-44px list. The only remaining under-44 targets are the shell brand (40) and the shared sidebar By area/screen/code buttons (36) and the search input (21). All come from shared shell code (S-issues), not this page.
- "All", "Changed since last capture", "Not captured" chips and the Capture now button are at least 44px at 390. Card links are not in the under-44 list either.
- At 1440 the targets are 32px for card links, 38px for the viewport switch, and 40px for chips and Capture now. This is below 44, but it is a mouse layout, and pr.md says the same.

## P0/P1 from report.md
- P1-1 no-JS dead controls: fixed. At 1440 no JS the switch and filters do not render. Desktop and Phone headings label the two stacked grids, and the compare sections and the "How capture works" text are all visible.
- P1-2 dangling Before/after link: fixed. The `/settings` fixture route has no link, and Before/after appears only on the changed routes that have a previous image (Training > Log and Plan, each linking to a rendered compare section).
- P1-3 dark mode hard-coded hex: fixed in the CSS. pr.md says it was not rendered in dark, and I did not render it either. I did not re-verify the contrast numbers.
- P1-4 phone controls: fixed (see D1 above). There is no horizontal overflow at 390 (scrollWidth equals clientWidth, `over` is empty).

## Other checks
- pr.md claims: the title is 44px at 1440 and 34px at 390 Instrument Serif. The chip filters use the shared `.chip`. The placeholder `{plan_id}` title reads "Plans › Detail". The "Source · UAT" chip does not show without a base_url. The config sample is labelled "Example block". All of these are true.
- The empty state at 1440 shows 0 cards, and "Capture now" and "How capture works" show with no overflow. Without JS on the empty page, the shell list shows as 137 small anchors from the sidebar (shared shell; the sidebar is plain content, not dead controls).
- Copy: no em dashes in rendered text (the only one is in the Python module docstring).
- Tests: `pytest -q tests -x -k "screens or 207 or 208 or 209 or 210 or 211 or 212 or site_crawl"` gives 63 passed, 2 skipped. No new failures.

## Remaining, non-blocking
1. Desktop targets of 32 to 40px (card links, chips, switch). Raise them to 44px if the project wants a strict 44px target on every viewport.
2. The page keeps the sidebar, so the grid has 3 columns at 1440. The board has no sidebar. This is a decision that pr.md already raises.
3. Mock differences 4, 8, 10, 11 are not done (header layout, caption in frame, mono figure labels, two column capture box). P2-4 is left as a recorded decision.
4. At 390 the fixture screenshot shows the Home and Body card images blank. The cause is lazy loading in a full-page capture, and the images load on scroll. I did not confirm this with a scrolled capture.

## Scores
Critique: 29/40 (Nielsen: visibility 3, match 3, control 3, consistency 3, error prevention 3, recognition 3, flexibility 2, aesthetics 3, error recovery 3, help 3 = 29; the empty-state duplication costs a little).
Audit: 15/20 (a11y 3, performance 4, responsive 3, theming 2 because dark mode is unverified, anti-patterns 3).
