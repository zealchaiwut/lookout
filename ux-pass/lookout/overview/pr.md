# B7 Overview: before and after

Files changed: `project_home.py` (markup and copy only), `site/assets/lookout.css` (between `/* ux:overview */` markers; the old inline `CSS` in `project_home.py` is reduced to the screenshot thumbnail rule). No shared shell code, `serve_site.py` or `trace_view.py` touched.

| View | Before | After |
|---|---|---|
| 1440, JS on | ![](before/live-1440.png) | ![](after/live-1440.png) |
| 390, JS on | ![](before/live-390.png) | ![](after/live-390.png) |
| 1440, no JS | ![](before/nojs-1440.png) | ![](after/nojs-1440.png) |
| 390, no JS | ![](before/nojs-390.png) | ![](after/nojs-390.png) |

## Issue by issue

| Issue | Status | What changed |
|---|---|---|
| P1-1 hierarchy | Fixed | h1 is 52 px serif (40 px on phone), Start here is a white panel with a one-line subtitle, 34 px serif numerals, bold 16 px titles. |
| P1-2 card surfaces | Fixed | Chips, cards, runtime boxes, feature cards use `--paper-2` with `--rule-solid` borders. Accent card has a full 1.5 px border and accent numeral (no side stripe). |
| P1-3 touch targets | Mostly fixed | Page links (Wiki, Trace, Open system diagram, Resync, Full history, Latest situation) get a 44 px hit area via padding and negative margin; phone gets 14 px. Cards are at least 44 px. Not fixed: shared sidebar `summary` rows and tab buttons (shared shell, other package). |
| P1-4 phone first screen | Already covered by A3 | Content is first on phone now; not touched here. |
| P1-5 Data sources actions | Partly fixed | Missing rows keep the cause and fix text and now add an "Open Resync" link (same panel toggle as the top bar). Section is a white card beside Recent changes. Not done: "Create it" and "See run log" links, since no file-creation or run-log target exists. |
| P2-1 `--ink-2` | Fixed | Page CSS uses `--muted`. |
| P2-2 How it runs | Fixed | Equal `flex: 1 1 180px` boxes, four fit in one row at 1440, the worker arrow points back (`←`), arrows hidden on phone, Web service box has the ink border, "Open system diagram" is in the heading row. |
| P2-3 feature cards | Fixed | Summary is hidden when it only repeats the title, long summaries clamp to two lines, grid min 300 px, links pinned to the card bottom. Diagram link remains data-conditional (no card has a mermaid block). |
| P2-4 Start here copy | Fixed | Each card has a description line; wiki card names the first page and the rest count; missing sources card links to `#data-sources`; two-column grid. "Triage N findings" still appears only when flags exist. |
| P2-5 sidebar and shell | Not in scope | Shared (A3 covers brand and tray). The pink tab tray still shows. |
| P2-6 Recent changes and empty line | Partly fixed | Section sits in a two-column grid with Data sources when present. The empty line is muted with a top rule. No `history.json` exists, so the section itself still cannot show (data, not UI). |
| P3-3 hard-coded green | Fixed | `--ok`. |
| P3-4 Situation line | Fixed | Folded into the source line as "Latest situation" link. |
| Copy | Fixed | Removed an em dash in "All clear." and the Situation line. |

## Score estimate

Critique about 31 / 40 (from 26), audit about 16 / 20 (from 14). Estimated from the fixes, not re-run with the detector.

## Tests run

`pytest tests/test_166 167 168 169 175 188 189 204` (54 passed). One test initially failed because the Resync link split the literal fix sentence; changed to append an "Open Resync" link instead. The full suite was not run: the worktree venv lacks `requests`, so unrelated modules fail to import (pytest was installed into the venv to run these).

## Remaining items

- Sidebar tab tray colour and `summary` target sizes (shared shell).
- Footer sha shows a dash (data gap).
- Recent changes cannot render without `history.json`.
- Focus ring for these links relies on the shared A2 rule.

## Needs a decision

1. Data sources "Create it" and "See run log" links: needs a target page or action. Without one the section only links to Resync.
2. Whether the Start here "missing sources" card should link to `#data-sources` (done) or to the situation note (previous behaviour).
3. Generating Recent changes from commits when `history.json` is absent would be a data change; not done.
