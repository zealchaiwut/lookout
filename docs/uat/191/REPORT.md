# UAT #191 — site vs docs/design/ui-v2 boards

Built with `render_site.py`, screenshots by `scripts/uat_shots.py` (Chrome for Testing, 1440 px, 390 px, JS off).
Pages: main (crux Overview), features, screens, wiki, diagrams, map, trace, findings, resync.

## Automated results
- `scripts/uat_crawl.py site`: 0 broken links, 0 board placeholders on all targets (was 12 broken).
- `scripts/check_contrast.py`: pass (light + dark).

## Fixed
- Vault-relative markdown links (`[x](map.md)`, `milestones/...`) rendered as dead hrefs on notes pages. They now point to the rendered note, or show as plain text with a tooltip when the target is not a vault note.

## Differences observed (not fixed)
- Global screens/features/diagrams/map/trace/findings pages are index stubs ("No Screens index has been generated yet") rather than the board layouts; per-project pages carry the content.
- Main: "Main features" and "Recent changes" are hidden for crux because there is no data (intended per SPEC).
- Footer on global pages shows `develop · — ·` (no sha) when built outside a git checkout.
- Only the Main (1440) and Screens (390) shots were inspected by eye; the rest were captured but not board-compared pixel by pixel.

## Follow-ups
1. Compare remaining shots against boards and file per-page diffs.
2. Build real global Screens/Features/Map/Trace/Findings landing pages or redirect to the last project.
3. Footer sha missing outside a git checkout.
4. Capture UAT-side screenshots needs login (see #185/#190).
